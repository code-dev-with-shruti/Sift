const EXAMPLES = ["find my TCS NQT registration", "the latest Sift README", "amazon recruitment"];

export default function Welcome({ onPick }) {
  return (
    <section className="welcome">
      <p className="kicker welcome-kicker">Your files, by meaning</p>
      <h1>
        <span className="headline-line">Find the right file.</span>
        <span className="headline-accent">Understand it instantly.</span>
      </h1>
      <p className="lede">
        Describe what you remember. Sift reads inside your documents and screenshots, and across
        Drive when it’s connected, then tells you which one fits.
      </p>
      <ul className="examples">
        {EXAMPLES.map((e) => (
          <li key={e}>
            <button onClick={() => onPick(e)}>{e}</button>
          </li>
        ))}
      </ul>
    </section>
  );
}