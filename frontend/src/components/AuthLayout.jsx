import Logo from "./Logo";

export default function AuthLayout({ children }) {
  return (
    <div className="auth">
      <main className="auth-main">
        <Logo />
        <div className="auth-form-wrap">{children}</div>
        <p className="auth-foot">Only connect folders and accounts you have permission to search.</p>
      </main>

      <aside className="auth-side">
        <p className="auth-pitch">Search for what the file says, not what it’s called.</p>
        <div className="desk" aria-hidden="true">
          <div className="desk-query">invoice that charges a late fee</div>
          <div className="sheet sheet-back" />
          <div className="sheet sheet-mid" />
          <div className="sheet sheet-front">
            <p className="sheet-name">scan_0042.pdf</p>
            <p className="sheet-title">Invoice</p>
            <div className="sheet-cols">
              <p>Studio Meridian<br />14 Lake Road</p>
              <p>No. 1187<br />3 March</p>
            </div>
            <dl>
              <div><dt>Brand guidelines</dt><dd>48,000</dd></div>
              <div><dt>Packaging, two rounds</dt><dd>31,500</dd></div>
              <div><dt>Total</dt><dd>79,500</dd></div>
            </dl>
            <p>
              Payment is due within 14 days of the date above. <mark>A late fee of 2% is added for each
              month the balance is unpaid.</mark> Please quote the invoice number with your transfer.
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}
