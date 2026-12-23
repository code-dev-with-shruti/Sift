import { useEffect, useState } from "react";

const PAPERS = [
  {
    query: "invoice that charges a late fee",
    name: "scan_0042.pdf",
    title: "Invoice",
    meta: [["Studio Meridian", "14 Lake Road"], ["No. 1187", "3 March"]],
    rows: [["Brand guidelines", "48,000"], ["Packaging, two rounds", "31,500"], ["Total", "79,500"]],
    text: [
      "Payment is due within 14 days of the date above. ",
      "A late fee of 2% is added for each month the balance is unpaid.",
      " Please quote the invoice number with your transfer.",
    ],
  },
  {
    query: "when do I get my deposit back",
    name: "agreement_signed.pdf",
    title: "Rental agreement",
    meta: [["Flat 3B", "Canal Street"], ["11 months", "From 1 June"]],
    rows: [["Monthly rent", "22,000"], ["Maintenance", "1,800"], ["Deposit", "66,000"]],
    text: [
      "The flat is let furnished, as listed on page 4. ",
      "The deposit is returned within 30 days of handing back the keys,",
      " less the cost of any damage beyond normal wear.",
    ],
  },
  {
    query: "who is booking the venue",
    name: "notes-tuesday.docx",
    title: "Team offsite",
    meta: [["Planning call", "Tuesday, 4 pm"], ["Page 1 of 2", "Draft"]],
    rows: [["People", "24"], ["Nights", "2"], ["Budget", "180,000"]],
    text: [
      "We agreed on the second week of October. ",
      "Leela will book the venue by Friday and share the address.",
      " Everyone else sends their food choices to Tom.",
    ],
  },
];

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export default function DeskScene() {
  const [top, setTop] = useState(0);
  const [typed, setTyped] = useState(PAPERS[0].query.length);
  const [phase, setPhase] = useState("found");

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    let active = true;

    async function play() {
      let current = 0;
      await wait(4500);
      while (active) {
        const next = (current + 1) % PAPERS.length;
        setPhase("typing");
        setTyped(0);
        for (let n = 1; n <= PAPERS[next].query.length && active; n++) {
          await wait(45 + Math.random() * 50);
          setTyped(n);
        }
        await wait(350);
        if (!active) return;
        setPhase("turning");
        await wait(650);
        if (!active) return;
        current = next;
        setTop(next);
        setPhase("turned");
        await wait(550);
        if (!active) return;
        setPhase("found");
        await wait(6000);
      }
    }

    play();
    return () => {
      active = false;
    };
  }, []);

  const asking = phase === "typing" || phase === "turning";
  const query = PAPERS[asking ? (top + 1) % PAPERS.length : top].query;

  return (
    <div className={`desk is-${phase}`} aria-hidden="true">
      <div className="desk-query">{query.slice(0, typed)}<span className="caret" /></div>
      {PAPERS.map((paper, i) => {
        const depth = (i - top + PAPERS.length) % PAPERS.length;
        return (
          <div className={`sheet depth-${depth}`} key={paper.name}>
            <div className="sheet-page">
              <p className="sheet-name">{paper.name}</p>
              <p className="sheet-title">{paper.title}</p>
              <div className="sheet-cols">
                {paper.meta.map(([a, b]) => <p key={a}>{a}<br />{b}</p>)}
              </div>
              <dl>
                {paper.rows.map(([label, value]) => (
                  <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
                ))}
              </dl>
              <p>{paper.text[0]}<mark>{paper.text[1]}</mark>{paper.text[2]}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
