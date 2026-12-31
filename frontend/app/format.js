const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });
const calendar = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
const scale = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 });

export const usd = value => money.format(Number(value));
export const signed = value => Number(value) > 0 ? `+${usd(value)}` : usd(value);
export const dateLabel = value => calendar.format(new Date(value));
export const axisLabel = value => `$${scale.format(value)}`;
