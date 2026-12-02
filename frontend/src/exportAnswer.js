import * as XLSX from 'xlsx'

function splitTableRow(line) {
  const parts = line.split('|')
  return parts.slice(1, parts.length - 1).map((c) => c.trim())
}

function isTableRow(line) {
  return /^\|.*\|\s*$/.test(line)
}

function isTableSeparator(line) {
  return /^\|[\s|:-]+\|\s*$/.test(line)
}

function stripInlineMarkdown(text) {
  return text
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/\*(.*?)\*/g, '$1')
    .replace(/`(.*?)`/g, '$1')
}

export function parseMarkdownToRows(markdown) {
  const lines = markdown.split('\n')
  const rows = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]

    if (isTableRow(line) && isTableSeparator(lines[i + 1] || '')) {
      rows.push({ type: 'table-header', cells: splitTableRow(line) })
      i += 2
      while (i < lines.length && isTableRow(lines[i])) {
        rows.push({ type: 'table-row', cells: splitTableRow(lines[i]) })
        i++
      }
      continue
    }

    const headingMatch = line.match(/^(#{1,6})\s+(.*)/)
    if (headingMatch) {
      rows.push({ type: 'heading', level: headingMatch[1].length, text: stripInlineMarkdown(headingMatch[2]) })
      i++
      continue
    }

    const bulletMatch = line.match(/^\s*[-*]\s+(.*)/)
    if (bulletMatch) {
      rows.push({ type: 'bullet', text: stripInlineMarkdown(bulletMatch[1]) })
      i++
      continue
    }

    const numberedMatch = line.match(/^\s*\d+\.\s+(.*)/)
    if (numberedMatch) {
      rows.push({ type: 'bullet', text: stripInlineMarkdown(numberedMatch[1]) })
      i++
      continue
    }

    if (line.trim() === '') {
      i++
      continue
    }

    rows.push({ type: 'paragraph', text: stripInlineMarkdown(line.trim()) })
    i++
  }

  return rows
}

function buildSheetData(question, answerMarkdown) {
  const sheetData = [['Question'], [question || ''], []]
  const parsed = parseMarkdownToRows(answerMarkdown)

  for (const row of parsed) {
    if (row.type === 'table-header' || row.type === 'table-row') {
      sheetData.push(row.cells)
    } else if (row.type === 'heading') {
      sheetData.push([row.text])
    } else if (row.type === 'bullet') {
      sheetData.push(['', row.text])
    } else {
      sheetData.push([row.text])
    }
  }

  return sheetData
}

function autoSizeColumns(sheetData) {
  const widths = []
  for (const row of sheetData) {
    row.forEach((cell, idx) => {
      const len = String(cell ?? '').length
      widths[idx] = Math.max(widths[idx] || 10, Math.min(len + 2, 60))
    })
  }
  return widths.map((w) => ({ wch: w }))
}

export function exportAnswerToExcel(question, answerMarkdown) {
  const sheetData = buildSheetData(question, answerMarkdown)
  const worksheet = XLSX.utils.aoa_to_sheet(sheetData)
  worksheet['!cols'] = autoSizeColumns(sheetData)

  const workbook = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(workbook, worksheet, 'Answer')

  const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')
  XLSX.writeFile(workbook, `msme-answer-${stamp}.xlsx`)
}
