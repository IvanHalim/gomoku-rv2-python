// Runs the unmodified upstream browser core under Node. No network or DOM.
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const base = path.join(__dirname, '..', 'vendor', 'rv2-js');
const context = vm.createContext({BLACK: 1}); // empty Layout() references global BLACK upstream
for (const file of ['pattern','figure','line','layout','edge','vertex']) {
  vm.runInContext(fs.readFileSync(path.join(base, file+'.js'), 'utf8'), context, {filename:file+'.js'});
}
// Board constructor is never invoked. Only its static coordinate/book helpers run.
let board = fs.readFileSync(path.join(base, 'board.js'), 'utf8');
board = board.replace('window.board = new Board(document.getElementById(\'board\'));', '');
vm.runInContext(board, context, {filename:'board.js'});
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
context.payload = input;
const output = vm.runInContext(`
(function () {
  function fig(f) { return [f.number,f.offset,f.hand,f.pattern.type,f.pattern.white,f.pattern.length,f.pattern.rating]; }
  function snapshot(l) {
    return {hand:l.hand,count:l.count,type:l.type,rate:l.rate(),
      lines:l.lines.map(x=>[x.number,x.blen,x.wlen,x.stroke,x.inverse]),
      figures:l.figures.map(fig),gains:l.gains(Pattern.ONE),downs:l.downs(Pattern.ONE)};
  }
  return payload.map(function(c) {
    if(c.kind==='line') {
      let l = new Line(c.number);
      c.cells.forEach((h,i)=>{if(h>=0) l=l.putStone(i,h);});
      let fs=[];l.findFigures(fs,c.type===undefined?Pattern.ONE:c.type);
      return {figures:fs.map(fig),stroke:l.stroke,inverse:l.inverse};
    }
    if(c.kind==='transforms') {
      return c.squares.map(s=>[Board.squareTransCode(s),...Array.from({length:8},(_,k)=>[Layout.transSquare(s,k),Layout.transSquare(s,k,true)])]);
    }
    let l = new Layout(c.moves);
    if(c.incremental){ l=new Layout();c.moves.forEach(s=>{l=l.makeMove(s);}); }
    if(c.kind==='search') {
      let v=Vertex.estimate(l,c.attacker,c.all_edges,c.target,c.depth);
      return {state:v.state,rating:v.rating,moves:v.moves(),
        edges:v.edges===null?null:v.edges.map(e=>[e.square,e.vertex.state,e.vertex.rating])};
    }
    if(c.align!==undefined)l=l.alignType(c.align);
    if(c.swap!==undefined)l=l.swapHand(c.swap);
    return snapshot(l);
  });
})()`, context, {timeout:120000});
process.stdout.write(JSON.stringify(output));
