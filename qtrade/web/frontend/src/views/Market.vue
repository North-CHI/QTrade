<script setup>
import { ref, onMounted, watch } from 'vue'
import * as echarts from 'echarts'

const symbol = ref('SZ000001')
const chartRef = ref(null)
let chart = null

async function fetchDaily() {
  const res = await fetch(`/api/daily/${symbol.value}`)
  return await res.json()
}

async function renderChart() {
  const data = await fetchDaily()
  if (!data.length) return

  const dates = data.map(d => d.date)
  const closes = data.map(d => d.close)
  const volumes = data.map(d => d.volume || 0)
  const ohlc = data.map(d => [d.open || d.close, d.close, d.low || d.close, d.high || d.close])

  if (!chart) {
    chart = echarts.init(chartRef.value, 'dark')
  }

  chart.setOption({
    backgroundColor: '#1a1a2e',
    tooltip: { trigger: 'axis' },
    grid: [{ left: '8%', right: '8%', top: '8%', height: '55%' }, { left: '8%', right: '8%', top: '70%', height: '20%' }],
    xAxis: [{ type: 'category', data: dates, gridIndex: 0 }, { type: 'category', data: dates, gridIndex: 1 }],
    yAxis: [{ scale: true, gridIndex: 0 }, { scale: true, gridIndex: 1 }],
    series: [
      { name: 'K-Line', type: 'candlestick', data: ohlc, xAxisIndex: 0, yAxisIndex: 0, itemStyle: { color: '#4ade80', color0: '#f87171', borderColor: '#4ade80', borderColor0: '#f87171' } },
      { name: 'Volume', type: 'bar', data: volumes, xAxisIndex: 1, yAxisIndex: 1, itemStyle: { color: '#5a6380' } },
    ],
  })
}

onMounted(() => { renderChart() })
watch(symbol, () => { renderChart() })
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">Market</h2>
  <div class="card" style="margin-bottom:16px">
    <div style="display:flex;gap:12px;align-items:center">
      <label style="color:#5a6380;font-size:13px">Symbol:</label>
      <input v-model="symbol" style="width:200px" placeholder="SZ000001" />
      <button class="btn" @click="renderChart">Refresh</button>
    </div>
  </div>
  <div ref="chartRef" style="width:100%;height:500px;background:#1a1a2e;border-radius:8px"></div>
</template>