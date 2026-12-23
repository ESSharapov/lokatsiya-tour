import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {helpContent, helpFor, glossary} from '../src/helpContent.ts';
const sourceNames=['AnalystPages','DynamicsPage','GovernmentPages','InvestorPages','ResearcherPages'];
test('every static analytical card has explicit contextual help',()=>{
 for(const source of sourceNames){const text=readFileSync(new URL('../src/'+source+'.tsx',import.meta.url),'utf8');for(const m of text.matchAll(/<Card title="([^"]+)"/g))assert.ok(helpContent[m[1]],`${source}: ${m[1]}`);}
 for(const ending of ['месяцам','кварталам','годам'])assert.ok(helpContent['Динамика пользовательского интереса по '+ending]);
});
test('role-specific matrix and geography descriptions match point aggregation',()=>{
 assert.match(helpFor('Матрица «Интерес × позитив»','government').purpose,/населённый пункт/);
 assert.match(helpFor('Матрица «Интерес × позитив»','researcher').purpose,/туристический объект/);
 assert.match(helpFor('География интереса','researcher').purpose,/туристические объекты/);
});
test('glossary and contextual help use percent seasonality baseline',()=>{
 assert.match(helpContent['Месячный профиль и индекс сезонности'].interpretation,/100%/);
 assert.match(glossary['Индекс сезонности'],/100 ×/);
 assert.equal(Object.keys(glossary).length,11);
});
