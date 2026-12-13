import {fileURLToPath} from 'node:url';
import {defineConfig} from '@playwright/test';
const cwd=fileURLToPath(new URL('../Backend/',import.meta.url));
const python=process.env.PAPER_TEST_PYTHON||'python3.13';
export default defineConfig({testDir:'./PaperSystem/tests',testMatch:'**/access.spec.js',workers:1,reporter:'list',
 use:{baseURL:'http://127.0.0.1:5196',browserName:'chromium',viewport:{width:1440,height:1000},screenshot:'only-on-failure'},
 webServer:{command:`"${python}" tests/serve_paper_access_browser.py`,cwd,url:'http://127.0.0.1:5196/api/paper/access/status',reuseExistingServer:false,timeout:30000}});
