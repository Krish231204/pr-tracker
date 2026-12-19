import { useState } from 'react';

const MAX_ROWS = 8;
const MAX_MONTHS = 6;
const MIN_MONTHS = 3;

function monthsUpTo(last, length) {
  const [year, month] = last.split('-').map(Number);
  return Array.from({ length }, (_, i) => new Date(Date.UTC(year, month - length + i)).toISOString().slice(0, 7));
}

const monthName = (month) => new Date(`${month}-01T00:00:00Z`).toLocaleString('en', { month: 'short', timeZone: 'UTC' });

/** Count the merged pull requests per repository and month, like the sets of a match. */
function countSets(items, currentMonth) {
  let months = monthsUpTo(currentMonth, MAX_MONTHS);
  const first = months.findIndex((month) => items.some((item) => item.month === month));
  months = months.slice(first === -1 ? MIN_MONTHS : Math.min(first, MAX_MONTHS - MIN_MONTHS));
  const rows = Object.entries(Object.groupBy(items, (item) => item.repository)).map(([repository, merged]) => ({
    repository,
    sets: months.map((month) => merged.filter((item) => item.month === month).length),
    earlier: merged.filter((item) => item.month < months[0]).length,
    total: merged.length,
  }));
  rows.sort((a, b) => b.total - a.total || a.repository.localeCompare(b.repository));
  return { months, rows };
}

export default function Scoreboard({ report, leaveOut }) {
  const [everything, setEverything] = useState(false);
  const hidden = everything ? [] : leaveOut;
  const items = report.merged.items.filter((item) => !hidden.includes(item.repository));
  const total = report.merged.total - (report.merged.items.length - items.length);
  const { months, rows } = countSets(items, report.month);
  const hasEarlier = rows.some((row) => row.earlier > 0);
  const more = rows.length - MAX_ROWS;

  return (
    <section className="score">
      <h2>{total} merged</h2>
      <div className="board">
        <table>
          <thead>
            <tr>
              <th scope="col"><span className="hidden">Repository</span></th>
              {hasEarlier && <th scope="col">Before</th>}
              {months.map((month) => <th scope="col" key={month}>{monthName(month)}</th>)}
              <th scope="col">Total</th>
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, MAX_ROWS).map((row) => {
              const [owner, name] = row.repository.split('/');
              return (
                <tr key={row.repository}>
                  <th scope="row">
                    <a href={`https://github.com/${row.repository}/pulls?q=is%3Apr+is%3Amerged+author%3A${report.user.login}`}>
                      <img src={`https://github.com/${owner}.png?size=96`} alt="" width="44" height="44" loading="lazy" />
                      <span>{name}<small>{owner}</small></span>
                    </a>
                  </th>
                  {hasEarlier && <td data-zero={row.earlier === 0 || undefined}>{row.earlier}</td>}
                  {row.sets.map((count, i) => <td key={months[i]} data-zero={count === 0 || undefined}>{count}</td>)}
                  <td className="total">{row.total}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {more > 0 && <p>And {more} more {more === 1 ? 'repository' : 'repositories'}.</p>}
      {report.merged.items.length < report.merged.total && <p>The board shows the latest {report.merged.items.length}.</p>}
      {hidden.length > 0 && (
        <p>Without {hidden.join(', ')}, a side project with a friend. <button type="button" onClick={() => setEverything(true)}>Include it</button></p>
      )}
    </section>
  );
}
