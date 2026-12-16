const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')

// Spaces on the same line between JSX siblings become native text nodes.
const containers = new Set(['Box','View','ScrollView','Pressable','Animated.View','Fold','kit.Box','Fragment'])
let files = 0
for (const dir of ['apps/mobile','apps/mobile/src/app','packages/contracts/src']) {
  for (const file of fs.readdirSync(dir).filter(name => name.endsWith('.tsx'))) {
    const name = path.join(dir,file)
    const src = ts.createSourceFile(name,fs.readFileSync(name,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX)
    files++
    function visit(node) {
      if (ts.isJsxText(node) && (node.text.trim() || !/[\r\n]/.test(node.text))) {
        const parent = node.parent.openingElement?.tagName.getText(src) ?? 'Fragment'
        if (containers.has(parent)) {
          console.error(name,src.getLineAndCharacterOfPosition(node.pos).line+1,parent,JSON.stringify(node.text))
          process.exitCode = 1
        }
      }
      ts.forEachChild(node,visit)
    }
    visit(src)
  }
}
console.log(files,'TSX files checked for text directly inside native containers')
