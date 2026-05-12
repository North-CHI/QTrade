<script setup>
import { ref, onMounted, watch, computed } from 'vue'
import * as echarts from 'echarts'

const symbol = ref('SZ000001')
const freq = ref('daily')
const intradayDate = ref('')
const minDates = ref([])
const chartRef = ref(null)
let chart = null
const loading = ref(false)
const loadMsg = ref('')

const freqOptions = [
  { value: 'intraday', label: '分时' },
  { value: 'daily', label: '日K' },
  { value: 'weekly', label: '周K' },
  { value: 'monthly', label: '月K' },
]

async function fetchMinDates() {
  try {
    const res = await fetch(`/api/min_dates/${symbol.value}`)
    minDates.value = await res.json()
    if (minDates.value.length && !intradayDate.value) {
      intradayDate.value = minDates.value[minDates.value.length - 1]
    }
  } catch (e) { minDates.value = [] }
}

async function fetchDaily() {
  const res = await fetch(`/api/daily/${symbol.value}?freq=${freq.value}`)
  return await res.json()
}

async function fetchIntraday() {
  const res = await fetch(`/api/min/${symbol.value}?date=${intradayDate.value}`)
  return await res.json()
}

async function renderChart() {
  if (freq.value === 'intraday') {
    loading.value = true
    loadMsg.value = '正在加载分时数据...'
    await fetchMinDates()
    if (!minDates.value.length) {
      loading.value = false
      loadMsg.value = ''
      return
    }
    await renderIntradayChart()
    loading.value = false
    loadMsg.value = ''
  } else {
    loading.value = true
    loadMsg.value = '正在加载K线数据...'
    await renderKlineChart()
    loading.value = false
    loadMsg.value = ''
  }
}

async function renderKlineChart() {
  const data = await fetchDaily()
  if (!data.length) return

  const dates = data.map(d => d.date)
  const volumes = data.map(d => d.volume || 0)
  const ohlc = data.map(d => [d.open || d.close, d.close, d.low || d.close, d.high || d.close])

  if (!chart) chart = echarts.init(chartRef.value, 'dark')

  const startPercent = freq.value === 'daily' ? 60 : 0

  chart.setOption({
    backgroundColor: '#1a1a2e',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    grid: [
      { left: '10%', right: '8%', top: '6%', height: '54%' },
      { left: '10%', right: '8%', top: '68%', height: '18%' },
    ],
    xAxis: [
      { type: 'category', data: dates, gridIndex: 0, boundaryGap: true, axisLabel: { fontSize: 11 } },
      { type: 'category', data: dates, gridIndex: 1, boundaryGap: true, axisLabel: { fontSize: 11 } },
    ],
    yAxis: [
      { scale: true, gridIndex: 0, splitLine: { lineStyle: { color: '#2a2a3e' } } },
      { scale: true, gridIndex: 1, splitLine: { lineStyle: { color: '#2a2a3e' } } },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1], start: startPercent, end: 100, zoomOnMouseWheel: true, moveOnMouseMove: true, moveOnMouseWheel: false },
      { type: 'slider', xAxisIndex: [0, 1], bottom: '2%', height: 20, start: startPercent, end: 100, borderColor: '#2a2a3e', fillerColor: 'rgba(233,69,96,0.15)', handleStyle: { color: '#e94560' }, textStyle: { color: '#5a6380' }, dataBackground: { lineStyle: { color: '#5a6380' }, areaStyle: { color: '#16213e' } } },
    ],
    series: [
      { name: 'K线', type: 'candlestick', data: ohlc, xAxisIndex: 0, yAxisIndex: 0, itemStyle: { color: '#4ade80', color0: '#f87171', borderColor: '#4ade80', borderColor0: '#f87171' } },
      { name: '成交量', type: 'bar', data: volumes, xAxisIndex: 1, yAxisIndex: 1, itemStyle: { color: '#5a6380' } },
    ],
  }, true)
}

async function renderIntradayChart() {
  const data = await fetchIntraday()
  if (data.error) return
  if (!data.length) return

  const times = data.map(d => d.time)
  const closes = data.map(d => d.close)
  const avgPrices = data.map(d => d.avg_price)
  const volumes = data.map(d => d.volume)
  const prevClose = data[0].open || data[0].close
  const allPrices = closes.concat(avgPrices)
  const minP = Math.min(...allPrices)
  const maxP = Math.max(...allPrices)
  const padding = (maxP - minP) * 0.3 || prevClose * 0.02
  const yMin = Math.min(minP, prevClose) - padding
  const yMax = Math.max(maxP, prevClose) + padding

  if (!chart) chart = echarts.init(chartRef.value, 'dark')

  chart.setOption({
    backgroundColor: '#1a1a2e',
    tooltip: {
      trigger: 'axis',
      formatter: params => {
        const p = params[0]
        const price = p.data
        const change = ((price - prevClose) / prevClose * 100).toFixed(2)
        return `${p.axisValue}<br/>价格: ${price.toFixed(2)}<br/>涨跌: ${change}%`
      },
    },
    grid: [
      { left: '10%', right: '8%', top: '8%', height: '52%' },
      { left: '10%', right: '8%', top: '66%', height: '20%' },
    ],
    xAxis: [
      { type: 'category', data: times, gridIndex: 0, axisLabel: { fontSize: 11, color: '#5a6380' } },
      { type: 'category', data: times, gridIndex: 1, axisLabel: { show: false } },
    ],
    yAxis: [
      {
        gridIndex: 0, min: yMin.toFixed(2), max: yMax.toFixed(2),
        splitLine: { lineStyle: { color: '#2a2a3e' } },
        axisLabel: {
          formatter: v => {
            const pct = ((v - prevClose) / prevClose * 100).toFixed(2)
            return `${parseFloat(v).toFixed(2)}\n${pct}%`
          },
          fontSize: 11, color: '#5a6380',
        },
      },
      { gridIndex: 1, splitLine: { lineStyle: { color: '#2a2a3e' } } },
    ],
    series: [
      {
        name: '分时线', type: 'line', data: closes, xAxisIndex: 0, yAxisIndex: 0,
        smooth: false, symbol: 'none', lineStyle: { color: '#4ade80', width: 1.5 },
        areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(74,222,128,0.15)' }, { offset: 1, color: 'rgba(74,222,128,0.02)' }] } },
        markLine: {
          silent: true, symbol: 'none',
          data: [{ yAxis: prevClose.toFixed(2), lineStyle: { color: '#5a6380', type: 'dashed' }, label: { formatter: '昨收 {c}', color: '#5a6380' } }],
        },
      },
      {
        name: '均价线', type: 'line', data: avgPrices, xAxisIndex: 0, yAxisIndex: 0,
        smooth: false, symbol: 'none', lineStyle: { color: '#fbbf24', width: 1 },
      },
      {
        name: '成交量', type: 'bar', data: volumes, xAxisIndex: 1, yAxisIndex: 1,
        itemStyle: {
          color: (params) => {
            const idx = params.dataIndex
            return closes[idx] >= (idx > 0 ? closes[idx - 1] : prevClose) ? '#4ade80' : '#f87171'
          },
        },
      },
    ],
  }, true)
}

onMounted(() => { renderChart() })
watch([symbol, freq], () => { renderChart() })
watch(intradayDate, () => { if (freq.value === 'intraday') renderIntradayChart() })
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">行情图表</h2>
  <div class="card" style="margin-bottom:16px">
    <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
      <label style="color:#5a6380;font-size:13px">股票代码：</label>
      <input v-model="symbol" style="width:140px" placeholder="SZ000001" />

      <label style="color:#5a6380;font-size:13px">周期：</label>
      <div style="display:flex;gap:4px">
        <button
          v-for="f in freqOptions" :key="f.value"
          class="freq-btn"
          :class="{ active: freq === f.value }"
          @click="freq = f.value"
        >{{ f.label }}</button>
      </div>

      <div v-if="freq === 'intraday'" style="display:flex;gap:8px;align-items:center">
        <label style="color:#5a6380;font-size:13px">日期：</label>
        <select v-model="intradayDate" style="width:140px">
          <option v-for="d in minDates" :key="d" :value="d">{{ d }}</option>
        </select>
        <button class="btn" style="padding:6px 12px;font-size:13px" @click="renderIntradayChart">刷新</button>
      </div>

      <span v-if="freq !== 'intraday' && !loading" style="color:#5a6380;font-size:12px;margin-left:8px">滚轮缩放 | 左键拖拽平移</span>
    </div>
  </div>

  <!-- 加载提示 -->
  <div v-if="loading" class="card" style="margin-bottom:16px;text-align:center;padding:40px">
    <div style="color:#e94560;font-size:16px">{{ loadMsg }}</div>
    <div style="color:#5a6380;font-size:13px;margin-top:8px">首次查看需下载数据，请稍候...</div>
  </div>

  <!-- 无数据提示（分时图切换到没有分钟数据的股票时） -->
  <div v-if="!loading && freq === 'intraday' && !minDates.length" class="card" style="margin-bottom:16px;text-align:center;padding:40px">
    <div style="color:#f87171;font-size:16px">无分时数据</div>
    <div style="color:#5a6380;font-size:13px;margin-top:8px">该股票暂无分钟数据，正在尝试自动下载中...</div>
  </div>

  <div ref="chartRef" style="width:100%;height:520px;background:#1a1a2e;border-radius:8px"></div>
</template>

<style scoped>
.freq-btn {
  background: #16213e; color: #a8b2d1; border: 1px solid #2a2a3e;
  padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 13px;
}
.freq-btn:hover { border-color: #e94560; color: #e94560; }
.freq-btn.active { background: #e94560; color: #fff; border-color: #e94560; }
</style>