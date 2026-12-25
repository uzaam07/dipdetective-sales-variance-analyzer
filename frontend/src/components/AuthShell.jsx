import { Mark } from './Icon'

// Worked out from the sample file that ships with the app (sample_data/sales_sample.csv), so nothing here is invented.
const LINES = [
  ['Rice', 'fewer units sold', '\u2212\u20b936,580'],
  ['Cooking Oil', 'a lower average price', '\u2212\u20b930,420'],
  ['Tea', 'more units sold', '+\u20b97,680'],
  ['Everything else', '', '\u2212\u20b91,338'],
]

export default function AuthShell({ title, lead, children, footer }) {
  return (
    <div className="auth">
      <main id="main" className="auth-form">
        <p className="brand brand-plain">
          <Mark />
          DipDetective
        </p>
        <h1 className="page-title">{title}</h1>
        <p className="lead">{lead}</p>
        {children}
        {footer && <p className="auth-footer">{footer}</p>}
      </main>
      <figure className="auth-sample">
        <div className="receipt">
          <span className="stamp" aria-hidden="true">
            Explained
          </span>
          <p className="receipt-head">Sales fell by {'\u20b9'}60,658 ({'\u2212'}6.5%)</p>
          <ul className="receipt-lines">
            {LINES.map(([name, why, amount]) => (
              <li key={name}>
                <span>
                  {name}
                  {why && <span className="why">{why}</span>}
                </span>
                <span className="fig">{amount}</span>
              </li>
            ))}
            <li className="receipt-total">
              <span>Change</span>
              <span className="fig">{'\u2212\u20b9'}60,658</span>
            </li>
          </ul>
        </div>
        <figcaption className="receipt-note">Worked out from the sample file that comes with DipDetective.</figcaption>
      </figure>
    </div>
  )
}
