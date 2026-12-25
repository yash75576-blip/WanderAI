import numpy as np
import pytest

from app.recommender.catalog import get_catalog
from app.recommender.evaluate import load_profiles
from app.recommender.model import Space, SuggestionModel, fit, get_model, pairs, split


@pytest.fixture(scope="module")
def space():
    return Space(get_catalog())


@pytest.fixture(scope="module")
def cases(space):
    return split(space, load_profiles(get_catalog()))


def test_gradients_match_finite_differences(space, cases):
    model = SuggestionModel.create(space, 4, np.random.default_rng(0))
    batch = pairs(cases[0][500:504])
    _, grads = model.gradients(batch)
    for name, weights in model.w.items():
        spot = np.unravel_index(np.abs(grads[name]).argmax(), weights.shape)
        original, losses = weights[spot], []
        for nudge in (1e-5, -1e-5):
            weights[spot] = original + nudge
            losses.append(model.gradients(batch)[0])
        weights[spot] = original
        assert (losses[0] - losses[1]) / 2e-5 == pytest.approx(grads[name][spot], rel=1e-3)


def test_split_never_shows_the_target(cases):
    for part in cases:
        for traveller, target, *_ in part:
            assert target not in traveller.history


def test_training_reduces_loss(space, cases):
    examples = pairs(cases[0][:256])
    untrained = SuggestionModel.create(space, 4, np.random.default_rng(0)).gradients(examples)[0]
    assert fit(space, examples, epochs=5, size=4, decay=0.1).gradients(examples)[0] < untrained


def test_saved_model_follows_a_travellers_region(space):
    model = get_model(get_catalog())
    doha = next(i.id for i in space.items if i.city.name == "Doha")
    best = space.items[int(model.scores(space.traveller([("like", doha)])).argmax())]
    assert best.city.region == "Middle East"
