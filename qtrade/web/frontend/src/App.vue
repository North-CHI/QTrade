<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { RouterView, RouterLink } from 'vue-router'
import { useWebSocket } from './composables/websocket.js'

const { socket } = useWebSocket()
const logsExpanded = ref(false)
const logs = ref([])
const logBoxRef = ref(null)
const MAX_LOGS = 500

const levelTag = { info: '', error: 'tag-rejected', warning: 'tag-pending' }

function addLog(entry) {
  logs.value.push(entry)
  if (logs.value.length > MAX_LOGS) logs.value.splice(0, logs.value.length - MAX_LOGS)
  if (logsExpanded.value) {
    nextTick(() => {
      if (logBoxRef.value) logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight
    })
  }
}

function toggleLogs() {
  logsExpanded.value = !logsExpanded.value
  if (logsExpanded.value) {
    nextTick(() => {
      if (logBoxRef.value) logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight
    })
  }
}

function clearLogs() { logs.value = [] }

onMounted(async () => {
  // 加载历史日志
  try {
    const res = await fetch('/api/logs?lines=50')
    const lines = await res.json()
    for (const line of lines) {
      const level = line.includes('ERROR') ? 'error' : line.includes('WARNING') ? 'warning' : 'info'
      addLog({ level, message: line, time: '' })
    }
  } catch (e) { /* 静默 */ }

  // 实时日志推送
  socket.on('log_update', data => {
    const time = new Date().toLocaleTimeString()
    addLog({ level: data.level || 'info', message: data.message, time })
  })

  // 交易事件也写入日志
  socket.on('order_update', data => {
    const time = new Date().toLocaleTimeString()
    const dirLabel = { buy: '买入', sell: '卖出' }
    const statusLabel = { filled: '已成交', rejected: '已拒绝', submitted: '已提交' }
    addLog({ level: data.status === 'rejected' ? 'warning' : 'info',
      message: `[订单] ${data.symbol} ${dirLabel[data.direction] || data.direction} ${statusLabel[data.status] || data.status}`,
      time })
  })
  socket.on('trade_update', data => {
    const time = new Date().toLocaleTimeString()
    const dirLabel = { buy: '买入', sell: '卖出' }
    addLog({ level: 'info', message: `[成交] ${data.symbol} ${dirLabel[data.direction] || data.direction} ${data.volume}股 @ ${data.price}`, time })
  })
  socket.on('account_update', data => {
    const time = new Date().toLocaleTimeString()
    addLog({ level: 'info', message: `[账户] 资金=${data.cash?.toFixed(0)} 总值=${data.total_value?.toFixed(0)}`, time })
  })
  socket.on('position_update', data => {
    const time = new Date().toLocaleTimeString()
    addLog({ level: 'info', message: `[持仓] ${data.symbol} ${data.quantity}股 市值=${data.market_value?.toFixed(0)}`, time })
  })
})
</script>

<template>
  <div class="app-layout">
    <div class="app-main">
      <nav class="sidebar">
        <h2 class="logo">QTrade</h2>
        <RouterLink to="/">首页概览</RouterLink>
        <RouterLink to="/market">行情图表</RouterLink>
        <RouterLink to="/orders">订单管理</RouterLink>
        <RouterLink to="/backtest">策略回测</RouterLink>
        <RouterLink to="/risk">风控面板</RouterLink>
      </nav>
      <main class="content">
        <RouterView />
      </main>
    </div>
    <div class="log-panel">
      <div class="log-header" @click="toggleLogs">
        <span class="log-toggle">{{ logsExpanded ? '▼' : '▶' }}</span>
        <span style="color:#e6f1ff;font-size:14px;font-weight:600">系统日志</span>
        <span style="color:#5a6380;font-size:12px;margin-left:8px">{{ logs.length }} 条</span>
        <button v-if="logsExpanded" class="log-clear" @click.stop="clearLogs">清空</button>
      </div>
      <div v-if="logsExpanded" ref="logBoxRef" class="log-body">
        <div v-for="(log, i) in logs" :key="i" class="log-line" :class="levelTag[log.level] || ''">
          <span class="log-time">{{ log.time }}</span>
          <span class="log-msg">{{ log.message }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.app-layout { display: flex; flex-direction: column; height: 100vh; }
.app-main { display: flex; flex: 1; min-height: 0; }
.sidebar {
  width: 180px; background: #1a1a2e; padding: 20px 12px;
  display: flex; flex-direction: column; gap: 8px;
}
.logo { color: #e94560; margin: 0 0 16px; font-size: 20px; }
.sidebar a {
  color: #a8b2d1; padding: 8px 12px; border-radius: 6px;
  text-decoration: none; font-size: 14px;
}
.sidebar a:hover, .sidebar a.router-link-active {
  background: #16213e; color: #e94560;
}
.content { flex: 1; padding: 24px; overflow: auto; }

.log-panel { background: #0f0f1a; border-top: 1px solid #2a2a3e; }
.log-header {
  display: flex; align-items: center; gap: 6px; padding: 8px 16px;
  cursor: pointer; background: #1a1a2e;
}
.log-toggle { color: #e94560; font-size: 12px; }
.log-clear {
  margin-left: auto; background: transparent; border: 1px solid #2a2a3e;
  color: #5a6380; padding: 2px 10px; border-radius: 4px; cursor: pointer; font-size: 12px;
}
.log-clear:hover { border-color: #e94560; color: #e94560; }
.log-body {
  max-height: 200px; overflow-y: auto; padding: 8px 16px;
  font-family: 'Cascadia Code', Consolas, 'Courier New', monospace;
  font-size: 12px; line-height: 1.6;
}
.log-line { padding: 1px 0; }
.log-time { color: #5a6380; margin-right: 8px; }
.log-msg { color: #a8b2d1; }
.log-line.tag-rejected .log-msg { color: #f87171; }
.log-line.tag-pending .log-msg { color: #fbbf24; }
</style>