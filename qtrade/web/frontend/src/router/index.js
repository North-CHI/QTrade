import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '../views/Dashboard.vue'
import Market from '../views/Market.vue'
import Orders from '../views/Orders.vue'
import Backtest from '../views/Backtest.vue'
import Risk from '../views/Risk.vue'

const routes = [
  { path: '/', name: 'dashboard', component: Dashboard },
  { path: '/market', name: 'market', component: Market },
  { path: '/orders', name: 'orders', component: Orders },
  { path: '/backtest', name: 'backtest', component: Backtest },
  { path: '/risk', name: 'risk', component: Risk },
]

export default createRouter({ history: createWebHistory(), routes })