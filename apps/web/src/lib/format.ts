/** Locale-aware formatting for INR, kilometres, litres, durations and dates (Indian digit grouping). */
export type Locale = "en" | "hi";

const tag = (l: Locale) => (l === "hi" ? "hi-IN" : "en-IN");

export function inr(value: string | number, locale: Locale, fractionDigits = 2): string {
  return new Intl.NumberFormat(tag(locale), {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(Number(value));
}

export function num(value: string | number, locale: Locale, maxDigits = 1): string {
  return new Intl.NumberFormat(tag(locale), { maximumFractionDigits: maxDigits }).format(Number(value));
}

export function kmFromMeters(m: number, locale: Locale): string {
  const km = m / 1000;
  return num(km, locale, km < 10 ? 1 : km < 100 ? 1 : 0);
}

export function duration(seconds: number, locale: Locale): string {
  const mins = Math.max(1, Math.round(seconds / 60));
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  const unitH = locale === "hi" ? "घं" : "h";
  const unitM = locale === "hi" ? "मि" : "min";
  return h ? `${h} ${unitH} ${m} ${unitM}` : `${m} ${unitM}`;
}

export function date(iso: string | null | undefined, locale: Locale): string {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  return new Intl.DateTimeFormat(tag(locale), { day: "numeric", month: "short", year: "numeric" }).format(d);
}
