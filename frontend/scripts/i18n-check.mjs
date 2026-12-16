#!/usr/bin/env node
/**
 * 校验三种语言的界面文案是否一致。
 *
 * 三个文件（zh.ts / en.ts / fr.ts）都只是 `export default { ... }` 的对象字面量，没有 import
 * 也没有类型标注，所以这里直接把它们当 JS 求值，不引入 TypeScript 依赖。
 *
 * 报告三类问题：
 *   1. 某个 key 在另一种语言里缺失（运行时会回退到英文，用户会看到混排）；
 *   2. 某个 key 在另一种语言里多出来（通常意味着改名只改了一半）；
 *   3. 值是空字符串。
 *
 * 用法：node scripts/i18n-check.mjs   （或 npm run i18n:check）
 * 退出码：0 一致，1 有问题。
 */
import { readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const i18nDir = resolve(here, '..', 'src', 'i18n')
const LANGS = ['zh', 'en', 'fr']

/** 把 `export default {...}` 的 TS 文件当作 JS 求值。 */
function load(lang) {
  const path = join(i18nDir, `${lang}.ts`)
  const source = readFileSync(path, 'utf8')
  if (!/export\s+default/.test(source)) {
    throw new Error(`${path}: 找不到 export default`)
  }
  const body = source.replace(/export\s+default/, 'return')
  // eslint-disable-next-line no-new-func
  const value = new Function(body)()
  if (!value || typeof value !== 'object') {
    throw new Error(`${path}: export default 不是一个对象`)
  }
  return value
}

/** 展开成 "a.b.c" 形式的 key 列表，同时收集空值。 */
function flatten(object, prefix = '', keys = [], empty = []) {
  for (const [key, value] of Object.entries(object)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      flatten(value, path, keys, empty)
    } else {
      keys.push(path)
      if (value === '' || value === null || value === undefined) empty.push(path)
    }
  }
  return { keys, empty }
}

const messages = Object.fromEntries(LANGS.map((lang) => [lang, load(lang)]))
const flat = Object.fromEntries(
  LANGS.map((lang) => {
    const { keys, empty } = flatten(messages[lang])
    return [lang, { keys: new Set(keys), empty }]
  }),
)

let failed = false
const report = (title, lines) => {
  if (!lines.length) return
  failed = true
  console.log(`\n${title}`)
  for (const line of lines.slice(0, 60)) console.log(`  ${line}`)
  if (lines.length > 60) console.log(`  …… 另有 ${lines.length - 60} 条`)
}

for (const lang of LANGS) {
  for (const other of LANGS) {
    if (lang === other) continue
    const missing = [...flat[lang].keys].filter((key) => !flat[other].keys.has(key))
    report(
      `${lang}.ts 有、${other}.ts 缺失（${missing.length}）`,
      missing.map((k) => `${k} → ${other}.ts`),
    )
  }
}

for (const lang of LANGS) {
  report(`${lang}.ts 里值为空（${flat[lang].empty.length}）`, flat[lang].empty)
}

const total = flat.zh.keys.size
if (failed) {
  console.log(
    `\n界面文案不一致：以 ${total} 个 key 为基准，` + LANGS.map((l) => `${l} ${flat[l].keys.size}`).join('、'),
  )
  process.exit(1)
}

console.log(`界面文案一致：${LANGS.join(' / ')} 各 ${total} 个 key。`)
