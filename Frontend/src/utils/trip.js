export const planTitle = (plan) => `${plan.days.length} ${plan.days.length === 1 ? 'day' : 'days'} in ${plan.city.name}`;

export const longDate = (date) => new Date(`${date}T12:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });

/** A message the server wrote for the traveller, or `fallback`. */
export function errorText(err, fallback) {
  const detail = err.response?.data?.detail;
  return typeof detail === 'string' ? detail : fallback;
}
