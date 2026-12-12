const images = import.meta.glob("./art/*.jpg", {
  eager: true,
  import: "default",
});
export const art = (key) =>
  key?.startsWith("data:image/") ? key : images["./art/" + key + ".jpg"];
export function date(offset = 0) {
  const d = new Date(Date.now() + 5 * 3600000);
  d.setUTCDate(d.getUTCDate() + offset);
  return [
    d.getUTCFullYear(),
    String(d.getUTCMonth() + 1).padStart(2, "0"),
    String(d.getUTCDate()).padStart(2, "0"),
  ].join("-");
}
export const dateLabel = (d) =>
  new Date(d + "T12:00:00").toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
export const money = (n) => new Intl.NumberFormat("en-US").format(n) + " ₸";
export const duration = (n) =>
  [n >= 60 ? Math.floor(n / 60) + "h" : "", n % 60 ? (n % 60) + "m" : ""]
    .filter(Boolean)
    .join(" ");
export const start = (s) =>
  new Date(s.date + "T" + s.time + ":00+05:00").getTime();
export const features = ["interstellar", "spider", "batman", "blade"];
