/** Known score typed by the user: "1-0 1-1 2-1" (spaces, commas or one per line). */
export function parseScores(text: string): { scores: [number, number][]; error: string | null } {
  const scores: [number, number][] = []
  for (const tok of text.split(/[\s,;]+/).filter(Boolean)) {
    const m = /^(\d+)\s*[-:]\s*(\d+)$/.exec(tok)
    if (!m) return { scores, error: tok }
    scores.push([Number(m[1]), Number(m[2])])
  }
  return { scores, error: null }
}

function gameOver(a: number, b: number): boolean {
  const hi = Math.max(a, b)
  const lo = Math.min(a, b)
  return hi >= 30 || (hi >= 21 && hi - lo >= 2)
}

/** Index of the first score that cannot follow the previous one (one point at a time), or -1. */
export function badStep(scores: [number, number][], start: [number, number]): number {
  let [a, b] = start
  for (let k = 0; k < scores.length; k++) {
    const [x, y] = scores[k]
    const next = (x === a + 1 && y === b) || (x === a && y === b + 1)
    const newGame = gameOver(a, b) && ((x === 1 && y === 0) || (x === 0 && y === 1))
    if (!next && !newGame) return k
    ;[a, b] = [x, y]
  }
  return -1
}
