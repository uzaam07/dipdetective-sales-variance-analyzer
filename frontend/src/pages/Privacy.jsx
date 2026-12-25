import { Link } from 'react-router-dom'
import useTitle from '../lib/useTitle'

const FACTS = [
  ['Your sales file', 'It is held only until you confirm the analysis, then deleted at once. If you never finish, it is deleted after two hours at the latest. At most five files can wait at a time. The original file is never kept after the analysis is made.'],
  ['Saved analyses', 'The totals, tables and written explanation are kept, including the product and location names from your file. They stay until you delete them. You can keep up to 500.'],
  ['Your account', 'Your email address and a scrambled form of your password. The password cannot be read back, by you or by anyone else.'],
  ['Sign-in record', 'The time, address and result of each sign-in attempt, sign-out and password change, kept for 180 days. It is used to spot attacks on accounts.'],
  ['Deleting your account', 'Removes your account, settings and every saved analysis at once. The sign-in record stays for its 180 days, but your email address and account number are taken out of it.'],
  ['On this device', 'Your sign-in is kept in this browser until you sign out or it expires, after one hour by default. Your settings (theme, currency and usual comparison) stay on the device after you sign out.'],
  ['Who can see what', 'Site admins can see account email addresses, how many analyses each person has, and the sign-in record. The admin page does not show your files or analyses.'],
  ['Tracking', 'No advertising or analytics scripts are loaded. The site only talks to its own server.'],
]

export default function Privacy() {
  useTitle('Your data')
  return (
    <div className="narrow wide-list">
      <h1 className="page-title">Your data</h1>
      <p className="lead">What is kept about you, for how long, and how to remove it.</p>

      <dl className="facts">
        {FACTS.map(([term, text]) => (
          <div key={term}>
            <dt>{term}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>

      <section className="block" aria-labelledby="control-title">
        <h2 id="control-title" className="section-title">
          What you can do
        </h2>
        <ul className="rows">
          <li>
            <Link to="/history">Delete saved analyses</Link>
            <span className="about">Each one can be deleted from the history page or from its own page.</span>
          </li>
          <li>
            <Link to="/settings#data">Download your data</Link>
            <span className="about">One file with your account, settings, analyses and sign-in record.</span>
          </li>
          <li>
            <Link to="/settings#delete">Delete your account</Link>
            <span className="about">Asks for your password, then removes everything.</span>
          </li>
          <li>
            <Link to="/settings#devices">Sign out of every device</Link>
            <span className="about">Also in settings: change your password.</span>
          </li>
          <li>
            <Link to="/help">Read the file guide</Link>
            <span className="about">What a file needs, and what happens to bad rows.</span>
          </li>
        </ul>
      </section>
    </div>
  )
}
