import assert from 'node:assert/strict'
import test from 'node:test'
import { build } from 'vite'

test('dashboard builds primary color utilities and button styles', async () => {
  const { output } = await build({ build: { write: false, minify: false } })
  const css = output.filter(asset => asset.fileName.endsWith('.css'))
    .map(asset => asset.source).join('\n')

  assert.match(css, /\.text-primary-600\s*\{/)
  assert.match(css, /\.btn-primary\s*\{[^}]*background-color:/)
  assert.doesNotMatch(css, /@apply\b/)
})
