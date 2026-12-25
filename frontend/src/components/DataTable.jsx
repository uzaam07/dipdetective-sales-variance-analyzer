import { useState } from 'react'

// `initialRows` keeps a long table short, with a button to show the rest.
export default function DataTable({ caption, columns, rows, initialRows }) {
  const [all, setAll] = useState(false)
  const limited = Boolean(initialRows) && rows.length > initialRows
  const shown = limited && !all ? rows.slice(0, initialRows) : rows
  return (
    <>
      <div className="table-scroll" role="region" aria-label={caption} tabIndex={0}>
        <table className="stackable" role="table">
          <caption className="visually-hidden">{caption}</caption>
          <thead role="rowgroup">
            <tr role="row">
              {columns.map((c) => (
                <th key={c.key} scope="col" role="columnheader" className={c.numeric ? 'num' : undefined}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody role="rowgroup">
            {shown.map((row, i) => (
              <tr key={`${row.name ?? i}-${i}`} role="row" className={row.rank === 1 ? 'lead-row' : undefined}>
                {columns.map((c) => (
                  <td key={c.key} role="cell" data-label={c.label} className={c.numeric ? 'num' : undefined}>
                    {c.render ? c.render(row) : row[c.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {limited && (
        <p className="table-more">
          <button type="button" className="link-button" aria-expanded={all} onClick={() => setAll((v) => !v)}>
            {all ? 'Show fewer rows' : `Show all ${rows.length} rows`}
          </button>
        </p>
      )}
    </>
  )
}
