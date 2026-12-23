export const ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"];

export const keyOf = (r) => `${r.source || "local"}-${r.file_id}`;

// Version words are removed so SIFT_MD, SIFT_REVISED_MD and SIFT_LATEST_MD share one family.
const NOISE = /\b(revised|latest|final|updated|new|old|copy|draft|md|v\d+)\b/g;

export function familyOf(filename = "") {
  return filename
    .replace(/\.[^.]+$/, "")
    .toLowerCase()
    .replace(/\(\d+\)/g, " ")
    .replace(/[^a-z0-9]+/g, " ")
    .replace(NOISE, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function familyCounts(results) {
  const counts = {};
  for (const r of results) {
    const f = familyOf(r.filename);
    if (f) counts[f] = (counts[f] || 0) + 1;
  }
  return counts;
}

export const isPossibleVersion = (r, counts) => {
  const f = familyOf(r.filename);
  return Boolean(f) && counts[f] > 1;
};

// The last two folders are enough to recognise a file; the details panel has the whole path.
export function folderOf(path = "") {
  return path.split(/[\\/]/).filter(Boolean).slice(0, -1).slice(-2).join(" / ");
}

export function excerpt(r, max = 160) {
  const t = (r.summary || r.snippet || "").replace(/\s+/g, " ").trim();
  return t.length > max ? t.slice(0, max - 1) + "…" : t;
}

export function highlight(text = "", query = "") {
  const terms = [...new Set(query.toLowerCase().split(/\s+/).filter((t) => t.length > 2))];
  if (!terms.length || !text) return text;
  const pattern = new RegExp(
    `(${terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`,
    "gi"
  );
  // split with one capture group puts the matches at odd indexes
  return text.split(pattern).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part));
}
