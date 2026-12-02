import assert from 'node:assert/strict'
import { parseMarkdownToRows } from './exportAnswer.js'

function testHeadingsAndParagraphs() {
  const rows = parseMarkdownToRows('## Summary\nErode Industries is doing well.\n\nRevenue grew steadily.')
  assert.deepEqual(rows[0], { type: 'heading', level: 2, text: 'Summary' })
  assert.equal(rows[1].type, 'paragraph')
  assert.equal(rows[1].text, 'Erode Industries is doing well.')
  assert.equal(rows[2].text, 'Revenue grew steadily.')
}

function testBulletsAndNumberedLists() {
  const rows = parseMarkdownToRows('- First risk\n- Second risk\n1. Step one\n2. Step two')
  assert.equal(rows.filter((r) => r.type === 'bullet').length, 4)
  assert.equal(rows[0].text, 'First risk')
  assert.equal(rows[2].text, 'Step one')
}

function testMarkdownTable() {
  const md = '| Company | Revenue |\n| --- | --- |\n| Erode Industries | 1961.01 |\n| Sunrise Agro | 3450.39 |'
  const rows = parseMarkdownToRows(md)
  assert.deepEqual(rows[0], { type: 'table-header', cells: ['Company', 'Revenue'] })
  assert.equal(rows.filter((r) => r.type === 'table-row').length, 2)
  assert.deepEqual(rows[1].cells, ['Erode Industries', '1961.01'])
}

function testStripsInlineMarkdown() {
  const rows = parseMarkdownToRows('**Net margin** dropped to *2.1%* this year.')
  assert.equal(rows[0].text, 'Net margin dropped to 2.1% this year.')
}

testHeadingsAndParagraphs()
testBulletsAndNumberedLists()
testMarkdownTable()
testStripsInlineMarkdown()
console.log('Excel export parser self-check passed.')
