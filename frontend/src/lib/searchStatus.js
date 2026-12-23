const ACTIVE_INDEX_STATES = ["scanning", "extracting", "embedding"];

export const isIndexing = (local) => ACTIVE_INDEX_STATES.includes(local?.job?.status);

// What the sidebar can truthfully say about searching right now, or null while that's unknown.
// `todo` marks a message that needs the user to do something on the Sources page.
export function searchStatus({ online, local, drive }) {
  if (!online) return { text: "Search unavailable", bad: true };
  if (isIndexing(local)) return { text: "Preparing your files…" };
  if (local?.indexed_files > 0 || drive.state === "connected") return { text: "Ready to search" };
  if (local?.sources?.length) return { text: "Index your folders first", todo: true };
  if (!local || drive.state === "checking") return null;
  return { text: "Connect a source to start", todo: true };
}
