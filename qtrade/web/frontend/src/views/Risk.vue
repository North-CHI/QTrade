<script setup>
import { ref, onMounted } from 'vue'
import { useWebSocket } from '../composables/websocket.js'

const { socket } = useWebSocket()
const account = ref({ drawdown: 0 })
const rules = ref([
  { name: 'Cash Available', desc: 'Check available cash for buy orders', active: true },
  { name: 'Sell Quantity', desc: 'Check position quantity for sell orders', active: true },
  { name: 'Stop Loss (5%)', desc: 'Auto sell when price drops 5% below avg', active: true },
  { name: 'Stop Profit (10%)', desc: 'Auto sell when price rises 10% above avg', active: true },
  { name: 'Position Limit (30%)', desc: 'Single symbol max 30% of total value', active: true },
  { name: 'Max Drawdown (15%)', desc: 'Clear all positions on 15% drawdown', active: true },
  { name: 'Circuit Breaker', desc: 'Pause trading after 3 consecutive losses', active: true },
])

async function fetchAccount() {
  const res = await fetch('/api/account')
  account.value = await res.json()
}

onMounted(() => {
  fetchAccount()
  socket.on('account_update', data => { account.value = data })
})
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">Risk Control</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">Drawdown Monitor</div>
    <div style="display:flex;align-items:center;gap:16px">
      <div class="stat-value" :style="{color: account.drawdown > 0.05 ? '#f87171' : '#4ade80'}">
        {{ (account.drawdown * 100)?.toFixed(2) }}%
      </div>
      <div style="flex:1;background:#2a2a3e;height:24px;border-radius:12px;overflow:hidden">
        <div :style="{width: Math.min(account.drawdown / 0.15 * 100, 100) + '%', background: account.drawdown > 0.05 ? '#f87171' : '#4ade80', height: '24px', borderRadius: '12px', transition: 'width 0.3s'}"></div>
      </div>
      <span style="color:#5a6380;font-size:12px">Limit: 15%</span>
    </div>
  </div>

  <div class="card">
    <div class="card-title">Risk Rules</div>
    <table>
      <thead><tr><th>Rule</th><th>Description</th><th>Status</th></tr></thead>
      <tbody>
        <tr v-for="r in rules" :key="r.name">
          <td>{{ r.name }}</td><td>{{ r.desc }}</td>
          <td :class="r.active ? 'tag-filled' : 'tag-rejected'">{{ r.active ? 'Active' : 'Inactive' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>