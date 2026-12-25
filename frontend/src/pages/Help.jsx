import { Link } from 'react-router-dom'
import DataTable from '../components/DataTable'
import useTitle from '../lib/useTitle'

const COLUMNS = [
  { key: 'name', label: 'Column' },
  { key: 'holds', label: 'What it holds' },
  { key: 'example', label: 'Examples' },
  { key: 'needed', label: 'Needed?' },
]

const ROWS = [
  { name: 'Date', holds: 'The day of the sale', example: '2026-10-31, 31/10/2026, 31 Oct 2026', needed: 'Yes' },
  { name: 'Product', holds: 'What was sold', example: 'Rice 5 kg', needed: 'Yes' },
  { name: 'Quantity', holds: 'Units sold on that row', example: '12', needed: 'Yes' },
  { name: 'Revenue', holds: 'Money taken on that row', example: '\u20b91,23,456.50, 2000', needed: 'Yes' },
  { name: 'Location', holds: 'Shop, town or branch', example: 'Coimbatore', needed: 'No, but it adds a location view' },
  { name: 'Unit price', holds: 'The price of one unit', example: '48.50', needed: 'No. It fills in revenue when that is blank' },
]

const SAMPLE = `Date,Product,Region,Quantity,Revenue
2026-10-01,Rice,Coimbatore,12,5400
2026-10-01,Tea,Madurai,8,2400
2026-10-02,Cooking Oil,Coimbatore,5,1250`

const FACTS = [
  ['Dates', 'A date like 2026-10-31 is read as written. A date like 05/10/2026 is read day first, as 5 October. A time and a time zone may follow the date. The day you wrote is the day that is used.'],
  ['Money', 'Currency signs, thousands commas (including lakh style, 1,23,456), the letters Rs, and brackets for a refund such as (500) are all fine.'],
  ['File type', 'A CSV with commas, semicolons or tabs. Files saved from Excel work, including the Unicode text option. The usual Windows and UTF-8 encodings are read.'],
  ['Size', 'Up to 10 MB, 500,000 rows and 100 columns by default. Split a bigger file by year.'],
  ['Skipped rows', 'A row with an unreadable date, quantity or revenue is skipped, and the analysis tells you how many were skipped and why. A single amount above one trillion is treated as a mistake and skipped too.'],
  ['Copies and refunds', 'Rows that are exact copies are counted as separate sales, and you are told how many. Negative revenue is treated as a refund and lowers the total.'],
]

const FAQ = [
  ['Which periods does it compare?', 'This month, this week, or this month a year earlier. They count back from the latest sale in your file, not from today, so an older file still works. You can also pick any two ranges of dates yourself.'],
  ['What do volume, price and mix mean?', 'Volume is the change from selling more or fewer units. Price is the change from a different average price. Mix is the change from buyers moving between cheaper and pricier products. The three add up to the change.'],
  ['Is the explanation written by an AI?', 'No. It is built from fixed rules and templates, using only the numbers in your file. The same file with the same dates always gives the same words.'],
  ['Is my file kept?', 'Only until you confirm the analysis, and never more than two hours. The saved result stays until you delete it. The page called Your data has the details.'],
  ['How do I share a result?', 'Open an analysis, then download the PDF or CSV, copy the explanation, or print the page.'],
  ['Why are some names question marks in the PDF?', 'The PDF uses standard fonts that cannot print every script, so names in Tamil, Hindi and similar scripts show as question marks there. The screen and the CSV show them correctly.'],
]

export default function Help() {
  useTitle('Help')
  return (
    <div className="narrow wide-list">
      <h1 className="page-title">Prepare your sales file</h1>
      <p className="lead">
        Any sales export will do if it has a date, a product, a quantity and a revenue figure on every row. You choose
        which column is which after you upload, so the headings do not have to match.
      </p>
      <div className="actions">
        <Link to="/new" className="button">
          Upload a file
        </Link>
        <a href="/sales_sample.csv" download>
          Download a sample CSV
        </a>
      </div>

      <section className="block" aria-labelledby="columns-title">
        <h2 id="columns-title" className="section-title">
          What your file needs
        </h2>
        <DataTable caption="Columns your file can have" columns={COLUMNS} rows={ROWS} />
      </section>

      <section className="block" aria-labelledby="layout-title">
        <h2 id="layout-title" className="section-title">
          A layout to copy
        </h2>
        <p className="hint">One heading row, then one row for each sale or each day of sales.</p>
        <pre className="sample-csv">
          <code>{SAMPLE}</code>
        </pre>
      </section>

      <section className="block" aria-labelledby="formats-title">
        <h2 id="formats-title" className="section-title">
          What it understands
        </h2>
        <dl className="facts">
          {FACTS.map(([term, text]) => (
            <div key={term}>
              <dt>{term}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="block" aria-labelledby="faq-title">
        <h2 id="faq-title" className="section-title">
          Questions
        </h2>
        <div className="faq">
          {FAQ.map(([question, answer]) => (
            <details key={question}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </section>

      <p className="hint block">
        Something not working? Check the notes on the analysis page, under Things to know. They list every row that was
        skipped and why. You can also read <Link to="/data">what is kept about you</Link>.
      </p>
    </div>
  )
}
