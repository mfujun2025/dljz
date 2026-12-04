// 从 index.html 中提取 const articles = [...] 数据，输出为 articles.json
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const start = html.indexOf('const articles = ');
if (start < 0) throw new Error('articles array not found');
const bracketStart = html.indexOf('[', start);
let depth = 0, inStr = null, inTpl = false, inComment = false, end = -1;
for (let i = bracketStart; i < html.length; i++) {
  const c = html[i], prev = html[i-1];
  if (inTpl) {
    if (c === '\\') { i++; continue; }
    if (c === '`') inTpl = false;
    continue;
  }
  if (inStr) {
    if (c === '\\') { i++; continue; }
    if (c === inStr) inStr = null;
    continue;
  }
  if (c === '`' ) { inTpl = true; continue; }
  if (c === '"' || c === "'") { inStr = c; continue; }
  if (c === '[') depth++;
  else if (c === ']') { depth--; if (depth === 0) { end = i + 1; break; } }
}
if (end < 0) throw new Error('articles array end not found');
const arrSrc = html.slice(bracketStart, end);
const articles = eval(arrSrc);
fs.writeFileSync(path.join(__dirname, 'articles.json'), JSON.stringify(articles, null, 2), 'utf8');
console.log('extracted', articles.length, 'articles');
console.log('sample', articles[0].id, articles[0].title, 'content chars', articles[0].content.length);
