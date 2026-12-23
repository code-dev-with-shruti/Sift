const EXAMPLES = ["find my TCS NQT registration", "the latest Sift README", "amazon recruitment"];

export default function Welcome() {
  return (
    <section className="welcome">
      <h1>What are you looking for?</h1>
      <p>
        Describe it the way you remember it. Sift reads inside your documents and screenshots, and
        your Google Drive once it’s connected.
      </p>
    </section>
  );
}

export function Examples({ onPick }) {
  return (
    <section className="examples" aria-label="Example searches">
      <h2>Try one of these</h2>
      <ul>
        {EXAMPLES.map((e) => (
          <li key={e}>
            <button onClick={() => onPick(e)}>{e}</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
