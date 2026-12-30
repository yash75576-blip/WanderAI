import { longDate, planTitle } from './trip';

const latin = (text) => /^[\u0020-\u00ff\u2013\u2019]*$/.test(text);

/** Draws the plan as a PDF in the browser and downloads it. The PDF library loads only when this is used. */
export async function downloadPdf(plan, title) {
  const { jsPDF } = await import('jspdf');
  const pdf = new jsPDF({ unit: 'mm', format: 'a4' });
  const [left, right, bottom] = [18, 192, 280];
  let y = 22;
  // The PDF's built-in letters have no rupee sign.
  const money = (amount) => (Number(amount) ? `${plan.currency} ${Number(amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}` : 'Free');
  const room = (height) => {
    if (y + height > bottom) { pdf.addPage(); y = 20; }
  };
  const write = (text, { size = 10, bold = false, colour = '#374151', x = left, after = 1.5 } = {}) => {
    pdf.setFont('helvetica', bold ? 'bold' : 'normal').setFontSize(size).setTextColor(colour);
    const lines = pdf.splitTextToSize(text, right - x);
    const step = size * 0.45;
    lines.forEach((line) => { room(step); pdf.text(line, x, y); y += step; });
    y += after;
  };

  const name = latin(title) ? title : planTitle(plan); // other scripts need fonts of their own
  write(name, { size: 22, bold: true, colour: '#1E3B34', after: 1 });
  write(`${longDate(plan.days[0].date)} ${plan.days[0].date.slice(0, 4)}. ${plan.city.name}, ${plan.city.region}.`, { size: 11 });
  write(`Total ${money(plan.costs.total)}: ${money(plan.costs.stay)} stay, ${money(plan.costs.activities)} activities. Food and transport are not included.`, { size: 11, after: 5 });
  if (plan.hotel) {
    write('Where you stay', { size: 13, bold: true, colour: '#1E3B34' });
    write(plan.hotel.name, { size: 11, bold: true, after: 0.5 });
    write(`${money(plan.hotel.cost)} a night for each room, ${plan.nights} ${plan.nights === 1 ? 'night' : 'nights'}, ${plan.rooms} ${plan.rooms === 1 ? 'room' : 'rooms'}`, { after: 5 });
  }
  plan.days.forEach((day, n) => {
    room(28);
    write(`Day ${n + 1}, ${longDate(day.date)}`, { size: 13, bold: true, colour: '#1E3B34', after: 2 });
    if (!day.stops.length) write('A free day.', { after: 4 });
    day.stops.forEach((stop) => {
      room(16);
      if (stop.lunch_before) write('Lunch, about an hour', { x: left + 28, colour: '#6B7280' });
      pdf.setFont('helvetica', 'bold').setFontSize(10).setTextColor('#C2410C').text(`${stop.start}-${stop.end}`, left, y);
      write(stop.place.name, { x: left + 28, size: 11, bold: true, colour: '#111827', after: 0.5 });
      write(`${stop.place.category}, ${money(stop.place.cost)}. ${stop.hours ? `Open ${stop.hours}.` : 'Check the opening hours.'} About ${stop.travel_minutes} min to get there.`, { x: left + 28, after: 3 });
    });
    if (day.stops.length) write(`Back at ${plan.hotel ? 'the hotel' : 'the city centre'} by ${day.back_by}`, { x: left + 28, colour: '#6B7280', after: 6 });
  });
  write('Made with WanderAI. The places and prices come from a made-up dataset, and travel times are estimates.', { size: 8, colour: '#6B7280' });
  pdf.save(`${name.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'trip'}.pdf`);
}
