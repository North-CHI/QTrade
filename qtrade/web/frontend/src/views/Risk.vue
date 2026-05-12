<script setup>
import { ref, onMounted } from 'vue'
import { useWebSocket } from '../composables/websocket.js'

const { socket } = useWebSocket()
const account = ref({ drawdown: 0 })
const rules = ref([
  { name: '资金检查', desc: '买入时可用资金必须大于订单成本', active: true },
  { name: '持仓数量检查', desc: '卖出数量不能超过持仓数量', active: true },
  { name: '止损 (5%)', desc: '价格跌破均价5%时自动卖出', active: true },
  { name: '止盈 (10%)', desc: '价格涨破均价10%时自动卖出', active: true },
  { name: '仓位限制 (30%)', desc: '单标的市值不超过总资金30%', active: true },
  { name: '最大回撤 (15%)', desc: '组合回撤超过15%全部清仓', active: true },
  { name: '熔断机制', desc: '连续3次亏损后暂停交易30分钟', active: true },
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
  <h2 style="color:#e6f1ff;margin-bottom:20px">风控面板</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">回撤监控</div>
    <div style="display:flex;align-items:center;gap:16px">
      <div class="stat-value" :style="{color: account.drawdown > 0.05 ? '#f87171' : '#4ade80'}">
        {{ (account.drawdown * 100)?.toFixed(2) }}%
      </div>
      <div style="flex:1;background:#2a2a3e;height:24px;border-radius:12px;overflow:hidden">
        <div :style="{width: Math.min(account.drawdown / 0.15 * 100, 100) + '%', background: account.drawdown > 0.05 ? '#f87171' : '#4ade80', height: '24px', borderRadius: '12px', transition: 'width 0.3s'}"></div>
      </div>
      <span style="color:#5a6380;font-size:12px">限制：15%</span>
    </div>
  </div>

  <div class="card">
    <div class="card-title">风控规则</div>
    <table>
      <thead><tr><th>规则</th><th>说明</th><th>状态</th></tr></thead>
      <tbody>
        <tr v-for="r in rules" :key="r.name">
          <td>{{ r.name }}</td><td>{{ r.desc }}</td>
          <td :class="r.active ? 'tag-filled' : 'tag-rejected'">{{ r.active ? '生效中' : '已停用' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>