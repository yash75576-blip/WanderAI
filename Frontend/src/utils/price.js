// Formats a catalogue price in its own currency. The dataset has no exchange rates, so nothing is converted.
export function formatPrice(price, currency = 'INR') {
  if (price == null) return 'Price not listed';
  if (Number(price) === 0) return 'Free';
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency, maximumFractionDigits: 0 }).format(Number(price));
}
