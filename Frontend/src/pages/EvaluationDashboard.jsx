import { useState, useEffect } from 'react';
import { api } from '../api/mock';
import { BarChart3, TrendingUp, Loader2 } from 'lucide-react';

export default function EvaluationDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getEvaluation().then(res => {
      setData(res);
      setLoading(false);
    });
  }, []);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <Loader2 className="animate-spin text-brand-500" size={48} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Algorithm Evaluation</h1>
          <p className="text-gray-500">Live metrics comparing recommendation approaches</p>
        </div>
        <div className="bg-brand-50 p-3 rounded-2xl flex items-center gap-3">
          <TrendingUp className="text-brand-600" />
          <div>
            <p className="text-sm font-bold text-brand-800">Hybrid+Personalized</p>
            <p className="text-xs text-brand-600">Currently Active</p>
          </div>
        </div>
      </div>

      <div className="bg-white p-8 rounded-3xl shadow-sm border border-gray-100 mb-8">
        <h2 className="text-xl font-bold text-gray-900 mb-6 flex items-center gap-2">
          <BarChart3 className="text-gray-400" /> NDCG@5 Comparison
        </h2>
        
        <div className="space-y-6">
          {data.metrics.map((metric, idx) => (
            <div key={idx}>
              <div className="flex justify-between items-end mb-2">
                <span className="font-semibold text-gray-700">{metric.model}</span>
                <span className="font-bold text-gray-900 text-lg">{metric.ndcg.toFixed(2)}</span>
              </div>
              <div className="w-full h-4 bg-gray-100 rounded-full overflow-hidden">
                <div 
                  className={`h-full rounded-full transition-all duration-1000 ${
                    metric.model.includes('Personalized') ? 'bg-brand-500' : 'bg-gray-300'
                  }`}
                  style={{ width: `${metric.ndcg * 100}%`, animationDelay: `${idx * 200}ms` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white p-8 rounded-3xl shadow-sm border border-gray-100">
        <h2 className="text-xl font-bold text-gray-900 mb-6 flex items-center gap-2">
          <BarChart3 className="text-gray-400" /> Precision@5 Comparison
        </h2>
        
        <div className="space-y-6">
          {data.metrics.map((metric, idx) => (
            <div key={idx}>
              <div className="flex justify-between items-end mb-2">
                <span className="font-semibold text-gray-700">{metric.model}</span>
                <span className="font-bold text-gray-900 text-lg">{metric.precision.toFixed(2)}</span>
              </div>
              <div className="w-full h-4 bg-gray-100 rounded-full overflow-hidden">
                <div 
                  className={`h-full rounded-full transition-all duration-1000 ${
                    metric.model.includes('Personalized') ? 'bg-indigo-500' : 'bg-gray-300'
                  }`}
                  style={{ width: `${metric.precision * 100}%`, animationDelay: `${idx * 200}ms` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
