<script setup>
import { ref, onMounted } from 'vue'
import { useWebSocket } from '../composables/websocket.js'

const { socket } = useWebSocket()
const account = ref({ cash: 0, total_value: 0, available_cash: 0, positions_value: 0, drawdown: 0 })
const positions = ref([])
const recentTrades = ref([])

async function fetchAccount() {
  const res = await fetch('/api/account')
  account.value = await res.json()
}
async function fetchPositions() {
  const res = await fetch('/api/positions')
  positions.value = await res.json()
}
async function fetchOrders() {
  const res = await fetch('/api/orders')
  const orders = await res.json()
  recentTrades.value = orders.filter(o => o.status === 'filled').slice(0, 5)
}

const dirLabel = { buy: '买入', sell: '卖出' }
const statusLabel = { filled: '已成交', rejected: '已拒绝', pending: '待处理', submitted: '已提交', partial_filled: '部分成交', cancelled: '已撤销' }

onMounted(() => {
  fetchAccount()
  fetchPositions()
  fetchOrders()
  socket.on('account_update', data => { account.value = data })
  socket.on('position_update', () => fetchPositions())
  socket.on('trade_update', () => fetchOrders())
})
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">首页概览</h2>
  <div class="grid grid-4">
    <div class="card">
      <div class="card-title">总资产</div>
      <div class="stat-value">{{ account.total_value?.toLocaleString() }}</div>
    </div>
    <div class="card">
      <div class="card-title">可用资金</div>
      <div class="stat-value">{{ account.cash?.toLocaleString() }}</div>
    </div>
    <div class="card">
      <div class="card-title">持仓市值</div>
      <div class="stat-value">{{ account.positions_value?.toLocaleString() }}</div>
    </div>
    <div class="card">
      <div class="card-title">当前回撤</div>
      <div class="stat-value" :style="{color: account.drawdown > 0.05 ? '#f87171' : '#4ade80'}">
        {{ (account.drawdown * 100)?.toFixed(2) }}%
      </div>
    </div>
  </div>

  <div class="grid grid-2" style="margin-top:20px">
    <div class="card">
      <div class="card-title">持仓列表</div>
      <table v-if="positions.length">
        <thead><tr><th>代码</th><th>数量</th><th>均价</th><th>市值</th></tr></thead>
        <tbody>
          <tr v-for="p in positions" :key="p.symbol">
            <td>{{ p.symbol }}</td><td>{{ p.quantity }}</td>
            <td>{{ p.avg_price?.toFixed(2) }}</td>
            <td>{{ p.market_value?.toLocaleString() }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else style="text-align:center;color:#5a6380;padding:24px">暂无持仓</p>
    </div>
    <div class="card">
      <div class="card-title">近期成交</div>
      <table v-if="recentTrades.length">
        <thead><tr><th>代码</th><th>方向</th><th>数量</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="t in recentTrades" :key="t.order_id">
            <td>{{ t.symbol }}</td>
            <td :class="t.direction === 'buy' ? 'tag-buy' : 'tag-sell'">{{ dirLabel[t.direction] || t.direction }}</td>
            <td>{{ t.filled_volume }}</td>
            <td :class="'tag-' + t.status">{{ statusLabel[t.status] || t.status }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else style="text-align:center;color:#5a6380;padding:24px">暂无成交</p>
    </div>
  </div>
</template>