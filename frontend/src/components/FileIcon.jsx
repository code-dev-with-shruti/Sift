const KINDS = {
  pdf: "kind-pdf",
  doc: "kind-doc", docx: "kind-doc", gdoc: "kind-doc",
  xls: "kind-sheet", xlsx: "kind-sheet", csv: "kind-sheet",
  png: "kind-image", jpg: "kind-image", jpeg: "kind-image", webp: "kind-image",
  ppt: "kind-slides", pptx: "kind-slides",
};

export default function FileIcon({ extension }) {
  const ext = (extension || "").replace(".", "").toLowerCase();
  return (
    <span className={`file-icon ${KINDS[ext] || ""}`} aria-hidden="true">
      <span>{ext.slice(0, 4) || "file"}</span>
    </span>
  );
}
