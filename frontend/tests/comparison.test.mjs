import {test} from 'node:test';
import assert from 'node:assert/strict';
import {splitComparisonRows,wrapLabel} from '../src/comparisonUtils.ts';

test('hide exactly zero and unavailable deltas; keep all nonzero values without a sample-size threshold',()=>{
 const raw=[{name:'Рост',delta_pp:66.67},{name:'Без изменений',delta_pp:0},{name:'Нет данных',delta_pp:null},{name:'Очереди',delta_pp:-75},{name:'Небольшое изменение',delta_pp:.01}];
 const result=splitComparisonRows(raw);
 assert.deepEqual(result.changes.map(r=>r.name),['Очереди','Небольшое изменение','Рост']);
 assert.equal(result.zeros,1);assert.equal(result.missing,1);assert.equal(raw.length,5);
});
test('long Russian labels wrap without ellipses or lost characters',()=>{
 for(const name of ['Очереди и время ожидания','Состояние и удобство пешеходных маршрутов и навигационной инфраструктуры','ДлиннаяХарактеристикаБезПробеловДляПроверкиПереносаСтрок']){
  const wrapped=wrapLabel(name,20);
  assert.equal(wrapped.replace(/\s/g,''),name.replace(/\s/g,''));
  assert.ok(wrapped.split('\n').every(s=>s.length<=20));
  assert.ok(!wrapped.includes('...'));
 }
});
