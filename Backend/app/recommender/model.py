"""WanderAI's own suggestion model, trained from scratch on the dataset's traveller histories.

    python -m app.recommender.model    # trains, reports held-out accuracy, saves data/suggestions.npz

A two-tower network. The traveller tower sums learned vectors for past places, home and interests.
The place tower sums learned vectors for the item, its city, region, category and type. The score is
their dot product plus a learned weighting of direct matches, such as the share of past visits in the
same city. It is trained to pick the next new place out of the whole catalogue (softmax loss, Adam).
It uses NumPy only, and nothing leaves the machine.
"""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.recommender.catalog import Catalog, get_catalog
from app.recommender.query import region_key

PATH = Path(__file__).resolve().parents[2] / "data" / "suggestions.npz"
IGNORED = {"dismiss", "disliked_place", "search"}
MATCHES = ["city share", "region share", "category share", "type share", "visited city", "home city", "home region",
           "interest", "quality"]


@dataclass
class Traveller:
    history: list[int]  # item positions, oldest first
    home_city: int = -1
    regions: tuple[int, ...] = ()
    interests: tuple[int, ...] = ()


class Space:
    """Maps catalogue values to array positions."""

    def __init__(self, catalog: Catalog) -> None:
        self.items = list(catalog.items.values())
        self.ids = [i.id for i in self.items]
        self.position = {item_id: n for n, item_id in enumerate(self.ids)}
        self.cities = {c: n for n, c in enumerate(sorted(catalog.cities))}
        self.regions = {r: n for n, r in enumerate(sorted({region_key(c.region) for c in catalog.cities.values()}))}
        self.region_of_city = {c.id: self.regions[region_key(c.region)] for c in catalog.cities.values()}
        self.kinds = {k: n for n, k in enumerate(sorted({k for i in self.items for k in i.kinds}))}
        categories = {c: n for n, c in enumerate(sorted({i.category for i in self.items}))}
        types = {"hotel": 0, "poi": 1, "package": 2}
        self.city = np.array([self.cities[i.city.id] for i in self.items])
        self.region = np.array([self.region_of_city[i.city.id] for i in self.items])
        self.category = np.array([categories[i.category] for i in self.items])
        self.type = np.array([types[i.type] for i in self.items])
        self.quality = np.array([i.quality for i in self.items])
        self.has_kind = np.zeros((len(self.items), len(self.kinds)), dtype=bool)
        for n, item in enumerate(self.items):
            self.has_kind[n, [self.kinds[k] for k in item.kinds]] = True
        # Every item is described by five learned vectors: itself, city, region, category, type.
        sizes = [len(self.items), len(self.cities), len(self.regions), len(categories), len(types)]
        starts = np.cumsum([0, *sizes])
        columns = [np.arange(len(self.items)), self.city, self.region, self.category, self.type]
        self.tokens = np.stack([c + s for c, s in zip(columns, starts)], axis=1)
        self.token_count = int(starts[-1])

    def traveller(self, history, home_city=None, regions=(), interests=()) -> Traveller:
        """history holds (event, item id) pairs, oldest first."""
        home_city = home_city if home_city in self.cities else None
        areas = {self.regions[region_key(r)] for r in regions if region_key(r) in self.regions}
        if home_city:
            areas.add(self.region_of_city[home_city])
        return Traveller(
            [self.position[i] for event, i in history if event not in IGNORED and i in self.position],
            self.cities[home_city] if home_city else -1,
            tuple(sorted(areas)),
            tuple(sorted(self.kinds[k] for k in interests if k in self.kinds)),
        )

    def matches(self, t: Traveller) -> np.ndarray:
        """The direct-match inputs for every item, one column per entry of MATCHES."""
        out = np.zeros((len(self.items), len(MATCHES)))
        if t.history:
            past = np.array(t.history)
            for column, values in enumerate((self.city, self.region, self.category, self.type)):
                out[:, column] = np.bincount(values[past], minlength=values.max() + 1)[values] / len(past)
            out[:, 4] = out[:, 0] > 0
        out[:, 5] = self.city == t.home_city
        out[:, 6] = np.isin(self.region, t.regions)
        if t.interests:
            out[:, 7] = self.has_kind[:, list(t.interests)].any(1)
        out[:, 8] = self.quality
        return out


class SuggestionModel:
    def __init__(self, space: Space, weights: dict[str, np.ndarray]) -> None:
        self.space, self.w = space, weights

    @classmethod
    def create(cls, space: Space, size: int, rng: np.random.Generator) -> "SuggestionModel":
        shapes = {
            "place": (space.token_count, size), "past": (space.token_count, size),
            "home_city": (len(space.cities), size), "region": (len(space.regions), size),
            "interest": (len(space.kinds), size),
        }
        weights = {name: rng.normal(0, 0.1, shape) for name, shape in shapes.items()}
        weights["match"] = np.zeros(len(MATCHES))
        weights["bias"] = np.zeros(space.token_count)
        return cls(space, weights)

    def scores(self, t: Traveller) -> np.ndarray:
        s = self.space
        return self.w["place"][s.tokens].sum(1) @ self._user(t) + s.matches(t) @ self.w["match"] + self.w["bias"][s.tokens].sum(1)

    def likely_cities(self, t: Traveller) -> list[tuple[str, float]]:
        """City ids with the model's probability that the next place is there, highest first."""
        scores = self.scores(t)
        p = np.exp(scores - scores.max())
        by_city = np.bincount(self.space.city, p / p.sum(), minlength=len(self.space.cities))
        ids = list(self.space.cities)
        return [(ids[n], float(by_city[n])) for n in np.argsort(-by_city, kind="stable")]

    def _user(self, t: Traveller) -> np.ndarray:
        user = np.zeros(self.w["place"].shape[1])
        if t.history:
            user += self.w["past"][self.space.tokens[t.history]].sum(1).mean(0)
        if t.home_city >= 0:
            user += self.w["home_city"][t.home_city]
        if t.regions:
            user += self.w["region"][list(t.regions)].mean(0)
        if t.interests:
            user += self.w["interest"][list(t.interests)].mean(0)
        return user

    def gradients(self, batch: list[tuple[Traveller, int]]) -> tuple[float, dict[str, np.ndarray]]:
        s, w = self.space, self.w
        grads = {k: np.zeros_like(v) for k, v in w.items()}
        users = np.stack([self._user(t) for t, _ in batch])
        matches = np.stack([s.matches(t) for t, _ in batch])
        places = w["place"][s.tokens].sum(1)
        logits = users @ places.T + matches @ w["match"] + w["bias"][s.tokens].sum(1)
        for row, (t, _) in enumerate(batch):
            logits[row, t.history] = -np.inf  # only new places can be suggested
        logits -= logits.max(1, keepdims=True)
        p = np.exp(logits)
        p /= p.sum(1, keepdims=True)
        targets = np.array([target for _, target in batch])
        rows = np.arange(len(batch))
        loss = -np.log(p[rows, targets] + 1e-12).mean()

        error = p
        error[rows, targets] -= 1
        error /= len(batch)
        by_item, by_user = error.T @ users, error @ places
        for column in s.tokens.T:
            np.add.at(grads["place"], column, by_item)
            np.add.at(grads["bias"], column, error.sum(0))
        grads["match"] = np.einsum("bi,bif->f", error, matches)
        self._add_user_gradients(grads, [t for t, _ in batch], by_user)
        return loss, grads

    def _add_user_gradients(self, grads: dict[str, np.ndarray], travellers: list[Traveller], by_user: np.ndarray) -> None:
        for g, t in zip(by_user, travellers):
            if t.history:
                np.add.at(grads["past"], self.space.tokens[t.history].ravel(), g / len(t.history))
            if t.home_city >= 0:
                grads["home_city"][t.home_city] += g
            if t.regions:
                grads["region"][list(t.regions)] += g / len(t.regions)
            if t.interests:
                grads["interest"][list(t.interests)] += g / len(t.interests)

    def choice_gradients(self, batch: list[tuple[Traveller, int, int]]) -> tuple[float, dict[str, np.ndarray]]:
        """For (traveller, liked place, skipped place): the liked one should score higher (logistic loss)."""
        s, w = self.space, self.w
        grads = {k: np.zeros_like(v) for k, v in w.items()}
        users = np.stack([self._user(t) for t, *_ in batch])
        liked, skipped = (s.tokens[[row[n] for row in batch]] for n in (1, 2))
        gap = w["place"][liked].sum(1) - w["place"][skipped].sum(1)
        matches = np.stack([(m := s.matches(t))[a] - m[b] for t, a, b in batch])
        margin = (users * gap).sum(1) + matches @ w["match"] + w["bias"][liked].sum(1) - w["bias"][skipped].sum(1)
        loss = float(np.logaddexp(0, -margin).mean())
        error = -1 / (1 + np.exp(margin)) / len(batch)
        for tokens, sign in ((liked, 1), (skipped, -1)):
            for column in tokens.T:
                np.add.at(grads["place"], column, sign * error[:, None] * users)
                np.add.at(grads["bias"], column, sign * error)
        grads["match"] = error @ matches
        self._add_user_gradients(grads, [t for t, *_ in batch], error[:, None] * gap)
        return loss, grads

    def save(self, path=PATH) -> None:
        arrays = {k: v.astype(np.float32) for k, v in self.w.items()}
        np.savez_compressed(path, item_ids=np.array(self.space.ids), **arrays)

    @classmethod
    def load(cls, catalog: Catalog, path=PATH) -> "SuggestionModel":
        space = Space(catalog)
        with np.load(path) as saved:
            if saved["item_ids"].tolist() != space.ids:
                raise RuntimeError("The catalogue changed: run python -m app.recommender.model")
            return cls(space, {k: saved[k] for k in saved.files if k != "item_ids"})


def fit(space: Space, examples, epochs: int, size: int, decay: float, seed: int = 0, watch=None, rate: float = 0.01) -> SuggestionModel:
    """Adam with decoupled weight decay. `watch(model, epoch)` is called after each epoch."""
    rng = np.random.default_rng(seed)
    model = SuggestionModel.create(space, size, rng)
    m = {k: np.zeros_like(v) for k, v in model.w.items()}
    v2 = {k: np.zeros_like(v) for k, v in model.w.items()}
    step = 0
    for epoch in range(1, epochs + 1):
        order = rng.permutation(len(examples))
        for start in range(0, len(order), 128):
            batch = []
            for n in order[start : start + 128]:
                t, target = examples[n]
                # Hide parts of the profile at random, so the model also works for a new traveller
                # who has no history, or for an app user whose home city is unknown.
                hide_home = rng.random() < 0.4
                batch.append((
                    Traveller(
                        [] if rng.random() < 0.2 else t.history,
                        -1 if hide_home else t.home_city,
                        () if hide_home and rng.random() < 0.5 else t.regions,
                        () if rng.random() < 0.3 else t.interests,
                    ),
                    target,
                ))
            _, grads = model.gradients(batch)
            step += 1
            for k, g in grads.items():
                m[k] = 0.9 * m[k] + 0.1 * g
                v2[k] = 0.999 * v2[k] + 0.001 * g * g
                update = m[k] / (1 - 0.9**step) / (np.sqrt(v2[k] / (1 - 0.999**step)) + 1e-8)
                model.w[k] -= rate * update + (rate * decay * model.w[k] if k != "match" else 0)
        if watch:
            watch(model, epoch)
    return model


def split(space: Space, profiles) -> tuple[list, list, list]:
    """Each traveller's latest new place is the test, the one before it is validation, the rest train."""
    train, validation, test = [], [], []
    for user_id in sorted(profiles):
        p = profiles[user_id]
        cases, seen = [], set()
        for n, (event, item_id) in enumerate(p.history):
            if event not in IGNORED and item_id not in seen and n >= 1:
                cases.append((space.traveller(p.history[:n], p.home_city, (), p.interests), space.position[item_id], n, p))
            seen.add(item_id)
        for part, chosen in ((test, cases[-1:]), (validation, cases[-2:-1]), (train, cases[:-2])):
            part.extend(chosen)
    return train, validation, test


def summarise(space: Space, results) -> dict[str, float]:
    """results yields (scores with seen places set to -inf, target position)."""
    ranks, destinations = [], []
    for scores, target in results:
        order = np.lexsort((np.arange(len(scores)), -scores))
        ranks.append(1 + int(np.flatnonzero(order == target)[0]))
        best = np.full(len(space.cities), -np.inf)
        np.maximum.at(best, space.city, scores)
        destinations.append(space.city[target] in np.argsort(-best, kind="stable")[:5])
    ranks = np.array(ranks)
    return {
        "destination_in_top_5": round(float(np.mean(destinations)), 3),
        "hit_rate_at_10": round(float((ranks <= 10).mean()), 3),
        "mrr": round(float((1 / ranks).mean()), 3),
    }


def measure(score, space: Space, cases) -> dict[str, float]:
    """`score(traveller, profile, position)` returns one number per catalogue item."""

    def results():
        for traveller, target, position, profile in cases:
            scores = np.array(score(traveller, profile, position), dtype=float)
            # Anything already seen, even if dismissed, is not a candidate.
            scores[[space.position[i] for _, i in profile.history[:position]]] = -np.inf
            yield scores, target

    return summarise(space, results())


@lru_cache(maxsize=2)
def base_model(catalog: Catalog) -> SuggestionModel | None:
    """Trained on the dataset only."""
    return SuggestionModel.load(catalog) if PATH.is_file() else None


_learned: dict[Catalog, SuggestionModel] = {}  # models that visitors' choices improved: see learning.py


def use_model(catalog: Catalog, model: SuggestionModel | None) -> None:
    if model is None:
        _learned.pop(catalog, None)
    else:
        _learned[catalog] = model


def get_model(catalog: Catalog) -> SuggestionModel | None:
    return _learned.get(catalog) or base_model(catalog)


# Chosen on the validation places only.
SETTINGS = {"size": 8, "decay": 1.0, "epochs": 6}


def pairs(cases):
    return [(t, target) for t, target, *_ in cases]


def main() -> None:
    from app.recommender.evaluate import load_profiles

    catalog = get_catalog()
    space = Space(catalog)
    train, validation, test = split(space, load_profiles(catalog))
    held_out = fit(space, pairs(train + validation), **SETTINGS)
    print(json.dumps({"trained_on": len(train + validation), "test": measure(lambda t, *_: held_out.scores(t), space, test)}))
    # The app uses a model trained on everything. The accuracy above comes from the held-out one.
    fit(space, pairs(train + validation + test), **SETTINGS).save()


if __name__ == "__main__":
    main()
