export function formatDisplayDate(date = new Date(), format = 'DD MMM YYYY') {
  if (format === 'YYYY-MM-DD') {
    return date.toISOString().slice(0, 10);
  }
  return date.toLocaleDateString('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  });
}
