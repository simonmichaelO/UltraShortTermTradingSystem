import test from 'node:test';import assert from 'node:assert/strict';import {capitalCents} from '../src/input.js';
test('fictional capital uses exact cents without rounding',()=>{assert.equal(capitalCents('1'),100);assert.equal(capitalCents('1.01'),101);assert.equal(capitalCents('100000.00'),10000000);});
test('invalid capital cannot be rounded, clamped or defaulted',()=>{for(const value of ['1.005','0.99','100000.01','-2','1e3',' 1','01','NaN',''])assert.throws(()=>capitalCents(value));});
