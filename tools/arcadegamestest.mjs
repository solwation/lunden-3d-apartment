// #1577: rules for the computer games Klossar (line clears, levels, rotation, game over).
// node --test tools/arcadegamestest.mjs
import test from 'node:test';import assert from 'node:assert/strict';
import { BlocksGame, SHAPES } from '../src/blocks.js';
import { BLOCKS as B } from '../src/config.js';

test('Klossar: a seven-piece bag, then one full row clears for 100 × level',()=>{
 const g=new BlocksGame(()=>0);g.start();const seen=new Set([g.piece.type]);for(let i=0;i<6;i++){seen.add(g.next);g.next=g.draw();}
 assert.equal(seen.size,Object.keys(SHAPES).length);
 g.board[B.rows-1]=Array(B.cols).fill('Z');g.board[B.rows-1][0]='';g.board[B.rows-1][1]='';
 g.piece={type:'O',cells:SHAPES.O.map(c=>c.slice()),x:-1,y:0};const before=g.score,rows=g.hard();
 assert.equal(g.lines,1);assert.equal(g.score-before,rows*B.hardDrop+B.lineScores[1]);
 assert(g.board[B.rows-1].filter(Boolean).length===2,'the O piece top half remains on the floor row');
});
test('Klossar: four lines at once score the tetris value; levels rise every ten lines and speed up gravity',()=>{
 const g=new BlocksGame(()=>.5);g.start();g.lines=8;g.level=1;const slow=g.interval;
 for(let y=B.rows-4;y<B.rows;y++){g.board[y]=Array(B.cols).fill('T');g.board[y][9]='';}
 g.piece={type:'I',cells:[[0,0],[0,1],[0,2],[0,3]],x:9,y:0};g.hard();
 assert.equal(g.lines,12);assert.equal(g.level,2);assert(g.interval<slow);assert(g.score>=B.lineScores[4]);
 assert(g.board.every(r=>!r.every(Boolean)));
});
test('Klossar: walls block moves, rotation kicks off the wall, gravity locks, a blocked spawn ends the game',()=>{
 const g=new BlocksGame(()=>.3);g.start();while(g.move(-1));assert.equal(Math.min(...g.piece.cells.map(c=>c[0]))+g.piece.x,0);
 g.piece={type:'I',cells:[[1,0],[1,1],[1,2],[1,3]],x:-1,y:2};assert(g.rotate(1));assert(g.piece.cells.every(([x])=>g.piece.x+x>=0));
 const pieces=g.pieces;g.step(250);for(let i=0;i<200&&g.pieces===pieces;i++)g.step(250);assert.equal(g.pieces,pieces+1);
 for(let y=0;y<B.rows;y++)g.board[y]=Array(B.cols).fill('').map((_,x)=>x%2?'S':'');g.piece=null;
 g.next='O';g.spawn();assert.equal(g.over,true);assert.equal(g.running,false);
 const r=g.result();assert(Number.isInteger(r.score)&&Number.isInteger(r.ms));
});
