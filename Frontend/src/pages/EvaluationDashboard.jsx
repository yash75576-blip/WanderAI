import { useState, useEffect } from 'react';
import { getEvaluation } from '../api/wanderai';
import { BarChart3, Loader2 } from 'lucide-react';

function BarList({ title, note, rows, field, percent = false, max = 1 }) {
  return (
    <div className="bg-white p-5 md:p-8 rounded-3xl shadow-sm border border-gray-100 mb-8">
      <h2 className="text-xl font-bold text-gray-900 mb-2 flex items-center gap-2">
        <BarChart3 className="text-gray-400 shrink-0" /> {title}
      </h2>
      <p className="text-sm text-gray-500 mb-6">{note}</p>
      <div className="space-y-6">
        {rows.map((row) => (
          <div key={row.model}>
            <div className="flex justify-between items-end gap-4 mb-2">
              <span className="font-semibold text-gray-700">{row.model}</span>
              <span className="font-bold text-gray-900 text-lg">
                {percent ? `${(row[field] * 100).toFixed(1)}%` : row[field].toFixed(max === 1 ? 2 : 1)}
              </span>
            </div>
            <div className="w-full h-4 bg-gray-100 rounded-full overflow-hidden">
              <div className="h-full rounded-full bg-brand-500" style={{ width: `${(row[field] / max) * 100}%` }} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function EvaluationDashboard() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getEvaluation().then(setData).catch(() => setFailed(true));
  }, []);

  if (failed) {
    return <p className="text-center text-gray-500 py-16">The evaluation results could not be loaded.</p>;
  }
  if (!data) {
    return (
      <div className="flex justify-center items-center h-64">
        <Loader2 className="animate-spin text-brand-500" size={48} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto animate-fade-in">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Algorithm Evaluation</h1>
        <p className="text-gray-500">Saved results from the last evaluation run on the hackathon dataset</p>
      </div>

      <BarList
        title="Search quality (NDCG)"
        note={`${data.search.queries} shared test queries. The labels mostly reward the right city, so compare with "City filter only".`}
        rows={data.search.metrics}
        field="ndcg"
      />
      <BarList
        title="Search precision"
        note="Share of the top results labelled relevant or ideal."
        rows={data.search.metrics}
        field="precision"
      />
      <BarList
        title="Next city predicted in the top 5"
        note={`Each of ${data.next_place.users} travellers' latest new place was hidden, then predicted. This dataset spreads visits evenly within a home region, so the estimated limit is about ${Math.round(data.next_place.estimated_limit * 100)}%.`}
        rows={data.next_place.metrics}
        field="destination_in_top_5"
        percent
      />
      <BarList
        title="Activities in a three-day trip"
        note={`One trip to each of ${data.planner.trips} cities, with the same opening hours, travel times and lunch breaks for every method.`}
        rows={data.planner.metrics}
        field="activities"
        max={15}
      />
      <BarList
        title="Fair group trips"
        note={`How much of their own ideal trip the least satisfied traveller gets. ${data.groups.groups} made-up groups of ${data.groups.size}, each person with two random interests, on ${data.groups.days}-day trips.`}
        rows={data.groups.metrics}
        field="least_satisfied"
        percent
      />
      <BarList
        title="Hotel review model"
        note={`How often praise scores above a complaint, where 50% is a coin toss. Ours learned from the ratings of ${data.reviews.english_reviews.toLocaleString('en-IN')} English reviews; the untrained one is the language model alone. These are small checks, because the reviews repeat few sentences: the ${data.reviews.other_language_sentences} sentences in ${data.reviews.other_languages} other languages were labelled by hand and also looked at while choosing the settings.`}
        rows={[
          { model: 'English remarks seen in training, ours', value: data.reviews.known_english_ordered },
          { model: 'English remarks seen in training, untrained', value: data.reviews.untrained_known_english_ordered },
          { model: 'Other languages, ours', value: data.reviews.other_languages_ordered },
          { model: 'Other languages, untrained', value: data.reviews.untrained_other_languages_ordered },
          { model: 'New kinds of English remark, ours', value: data.reviews.unseen_english_ordered },
          { model: 'New kinds of English remark, untrained', value: data.reviews.untrained_unseen_english_ordered },
        ]}
        field="value"
        percent
      />
    </div>
  );
}
