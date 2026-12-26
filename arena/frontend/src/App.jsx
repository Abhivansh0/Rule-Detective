import { useEffect, useState } from 'react'
import { Show, SignInButton, SignUpButton, UserButton, useAuth } from '@clerk/react'
import { createGame, getGame, queryGame, submitCode } from './api'
import './index.css'

const MAX = 25
const STARTER = 'def accepts(seq):\n    # seq is a list of 1 to 8 integers from 0 to 99\n    return True\n'
const TIERS = ['Simple patterns', 'Combined conditions', 'Order and position', 'Tier 3 rules with some false answers']

const load = (key) => {
  try { return JSON.parse(localStorage.getItem(key)) } catch { return null }
}
const save = (key, value) => {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* storage unavailable */ }
}

const pastGames = (root) => {
  try {
    return Object.keys(localStorage).filter((k) => k.startsWith(`${root}:`)).map(load).filter(Boolean).sort((a, b) => b.id - a.id)
  } catch { return [] }
}

function Desk() {
  const { getToken, userId } = useAuth()
  const root = `rd:${userId}`
  const [game, setGame] = useState(null)
  const [busy, setBusy] = useState(() => (load(root) ? 'Reopening your case…' : ''))
  const [error, setError] = useState('')
  const [input, setInput] = useState('')

  const update = (next) => {
    setGame(next)
    save(root, next?.id ?? null)
    if (next) save(`${root}:${next.id}`, next)
  }

  async function run(label, task) {
    setBusy(label)
    setError('')
    try { await task() } catch (e) {
      setError(e.message)
      if (e.status === 404) update(null)
    } finally { setBusy('') }
  }

  const restore = (id = load(root)) => run('Reopening your case…', async () => {
    if (!id) return
    const g = await getGame(getToken, id).catch((e) => {
      if (e.status === 404) localStorage.removeItem(`${root}:${id}`)
      throw e
    })
    update({ history: [], code: STARTER, ...load(`${root}:${id}`), id, tier: g.tier, used: g.queries_used, status: g.status })
  })

  useEffect(() => { restore() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const open = (tier) => run('Opening a case…', async () => {
    const g = await createGame(getToken, tier)
    setInput('')
    update({ id: g.game_id, tier, used: 0, status: g.status, history: [], code: STARTER })
  })

  function test(e) {
    e.preventDefault()
    const parts = input.split(/[\s,]+/).filter(Boolean)
    const seq = parts.map(Number)
    if (seq.length < 1 || seq.length > 8 || !parts.every((p) => /^\d{1,2}$/.test(p)))
      return setError('Enter 1 to 8 whole numbers from 0 to 99, separated by spaces or commas.')
    run('Testing…', async () => {
      const r = await queryGame(getToken, game.id, seq)
      const ok = r.result === true || r.result === 'accepted'
      update({ ...game, used: r.queries_used, history: [{ seq, ok }, ...game.history] })
      setInput('')
    })
  }

  function submit() {
    if (!window.confirm('Submit your answer? You can only submit once per case.')) return
    run('Scoring your answer…', async () => {
      const r = await submitCode(getToken, game.id, game.code)
      update({ ...game, status: r.status, percentage: r.percentage })
    })
  }

  const alerts = (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      <p aria-live="polite">{busy}</p>
    </>
  )

  if (!game) return (
    <section>
      <h2>Open a new case</h2>
      {alerts}
      <div className="tiers">
        {TIERS.map((text, i) => (
          <button key={text} disabled={!!busy} onClick={() => open(i + 1)}>
            <strong>Tier {i + 1}</strong>{text}
          </button>
        ))}
      </div>
      {error && load(root) && <button onClick={() => restore()}>Retry saved case</button>}
      <h3>Game history</h3>
      {!pastGames(root).length && <p>No games yet. Pick a tier to start one.</p>}
      <ul>
        {pastGames(root).map((g) => (
          <li key={g.id}>
            <span>
              Case {g.id}, tier {g.tier}: {g.used} tests, {g.status === 'active' ? 'in progress' : g.percentage != null ? `${g.percentage}%` : 'closed'}
            </span>
            <button disabled={!!busy} onClick={() => restore(g.id)}>{g.status === 'active' ? 'Continue' : 'View'}</button>
          </li>
        ))}
      </ul>
    </section>
  )

  const done = game.status !== 'active'
  const left = MAX - game.used

  return (
    <section>
      <div className="bar">
        <h2>Case {game.id}, tier {game.tier}</h2>
        <button disabled={!!busy} onClick={() => { setError(''); update(null) }}>
          {done ? 'Play again' : 'Back to cases'}
        </button>
      </div>
      {alerts}
      {done && (
        <p className="score">
          {game.percentage != null ? `Score: ${game.percentage}%` : 'This case is closed. Its score is not saved in this browser.'}
        </p>
      )}
      <div className="board">
        <div className="sheet">
          <h3>Evidence</h3>
          <p>{left} of {MAX} tests left</p>
          {!done && (
            <form onSubmit={test} className="bar">
              <input aria-label="Sequence" placeholder="e.g. 2 4 6" value={input} onChange={(e) => setInput(e.target.value)} />
              <button disabled={!!busy || left <= 0}>Test</button>
            </form>
          )}
          {game.used > game.history.length && <p>Some earlier tests are not saved in this browser.</p>}
          <ul>
            {game.history.map((h, i) => (
              <li key={game.history.length - i}>
                <code>{h.seq.join(', ')}</code>
                <b className={h.ok ? 'yes' : 'no'}>{h.ok ? '✓ Accepted' : '✗ Rejected'}</b>
              </li>
            ))}
          </ul>
        </div>
        <div className="sheet">
          <h3>Your theory</h3>
          <p>Write Python that returns True for sequences the rule accepts.</p>
          <textarea aria-label="Answer code" spellCheck="false" rows="14" readOnly={done}
            value={game.code} onChange={(e) => update({ ...game, code: e.target.value })} />
          {!done && <button disabled={!!busy || !game.code.trim()} onClick={submit}>Submit answer</button>}
        </div>
      </div>
    </section>
  )
}

function Signed() {
  const { userId } = useAuth()
  return <Desk key={userId} />
}

export default function App() {
  return (
    <main>
      <header className="bar">
        <h1>Rule Detective</h1>
        <Show when="signed-in"><UserButton /></Show>
      </header>
      <Show when="signed-out">
        <p>A hidden rule accepts some number sequences and rejects others. Test up to {MAX} sequences, then write code that matches the rule.</p>
        <div className="bar start">
          <SignInButton><button>Sign in</button></SignInButton>
          <SignUpButton><button>Sign up</button></SignUpButton>
        </div>
      </Show>
      <Show when="signed-in"><Signed /></Show>
    </main>
  )
}