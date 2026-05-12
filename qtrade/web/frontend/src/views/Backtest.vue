<script setup>
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { useWebSocket } from '../composables/websocket.js'

const { socket } = useWebSocket()
const strategies = ref([])
const form = ref({ strategy: 'double_ma', start_date: '2024-01-01', end_date: '2024-12-31', capital: 1000000, benchmark: 'SZ000001' })
const result = ref(null)
const chartRef = ref(null)
let chart = null
const running = ref(false)
const progressStep = ref('')
const progressPercent = ref(0)

const strategyLabel = { double_ma: '双均线策略', rsi: 'RSI超买超卖', boll: '布林带策略' }

async function fetchStrategies() {
  const res = await fetch('/api/strategies')
  strategies.value = await res.json()
}

async function runBacktest() {
  running.value = true
  result.value = null
  chart = null
  progressStep.value = '提交回测请求...'
  progressPercent.value = 0

  const res = await fetch('/api/backtest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
  })
  const data = await res.json()
  if (data.error) {
    result.value = data
    running.value = false
  }
}

function onProgress(data) {
  progressStep.value = data.step
  progressPercent.value = data.percent
}

async function onResult(data) {
  result.value = data
  running.value = false
  if (!data.error && data.daily_nav) {
    await nextTick()
    renderResultChart()
  }
}

function renderResultChart() {
  const el = chartRef.value
  if (!el) return
  if (!result.value || result.value.error || !result.value.daily_nav) return

  if (chart) chart.dispose()
  chart = echarts.init(el, 'dark')

  const navData = result.value.daily_nav
  const dates = navData.map(d => d.date)
  const strategyReturns = navData.map(d => +((d.nav - 1) * 100).toFixed(2))

  const seriesList = [
    {
      name: '策略累计收益率',
      type: 'line',
      data: strategyReturns,
      symbol: 'none',
      lineStyle: { width: 2, color: '#4ade80' },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(74,222,128,0.2)' },
            { offset: 1, color: 'rgba(74,222,128,0.02)' },
          ],
        },
      },
    },
  ]

  const legendData = ['策略累计收益率']

  // 参考股票曲线
  if (result.value.benchmark_nav) {
    const bmData = result.value.benchmark_nav
    // 参考股票日期可能与策略不完全一致，需要按策略日期对齐
    const bmMap = new Map(bmData.map(d => [d.date, d.cum_return_pct]))
    const bmReturns = dates.map(d => bmMap.has(d) ? bmMap.get(d) : null)
    const bmLabel = result.value.benchmark_symbol || '参考股票'
    seriesList.push({
      name: `${bmLabel} 累计收益率`,
      type: 'line',
      data: bmReturns,
      symbol: 'none',
      lineStyle: { width: 2, color: '#fbbf24' },
      connectNulls: true,
    })
    legendData.push(`${bmLabel} 累计收益率`)
  }

  chart.setOption({
    backgroundColor: '#1a1a2e',
    tooltip: {
      trigger: 'axis',
      formatter: params => {
        let lines = [params[0]?.axisValue]
        for (const p of params) {
          if (p.data != null) lines.push(`${p.seriesName}: ${p.data}%`)
        }
        return lines.join('<br/>')
      },
    },
    legend: {
      data: legendData,
      textStyle: { color: '#a8b2d1', fontSize: 12 },
      top: 10,
    },
    grid: { left: '10%', right: '8%', top: '18%', bottom: '25%' },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { color: '#5a6380', fontSize: 11 },
      boundaryGap: false,
    },
    yAxis: {
      type: 'value',
      name: '累计收益率(%)',
      nameTextStyle: { color: '#5a6380' },
      splitLine: { lineStyle: { color: '#2a2a3e' } },
      axisLabel: { color: '#5a6380', formatter: '{value}%' },
    },
    dataZoom: [
      { type: 'inside', start: 0, end: 100, zoomOnMouseWheel: true, moveOnMouseMove: true },
      { type: 'slider', bottom: '6%', height: 20, start: 0, end: 100, borderColor: '#2a2a3e', fillerColor: 'rgba(233,69,96,0.15)', handleStyle: { color: '#e94560' }, textStyle: { color: '#5a6380' } },
    ],
    series: seriesList,
  })
}

onMounted(() => {
  fetchStrategies()
  socket.on('backtest_progress', onProgress)
  socket.on('backtest_result', onResult)
})

onUnmounted(() => {
  if (chart) chart.dispose()
  socket.off('backtest_progress', onProgress)
  socket.off('backtest_result', onResult)
})
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">策略回测</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">运行回测</div>
    <div class="grid grid-5">
      <div>
        <label style="color:#5a6380;font-size:12px">策略</label>
        <select v-model="form.strategy">
          <option v-for="s in strategies" :key="s.name" :value="s.name">{{ strategyLabel[s.name] || s.name }}</option>
        </select>
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">起始日期</label>
        <input v-model="form.start_date" type="date" />
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">结束日期</label>
        <input v-model="form.end_date" type="date" />
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">参考股票</label>
        <input v-model="form.benchmark" placeholder="SZ000001" />
      </div>
      <div style="display:flex;align-items:flex-end">
        <button class="btn" @click="runBacktest" :disabled="running" style="width:100%">
          {{ running ? '运行中...' : '运行回测' }}
        </button>
      </div>
    </div>
  </div>

  <!-- 进度条 -->
  <div v-if="running" class="card" style="margin-bottom:20px">
    <div class="card-title">回测进度</div>
    <div style="display:flex;align-items:center;gap:16px;margin-bottom:8px">
      <div class="stat-value" style="font-size:18px;color:#e94560">{{ progressPercent }}%</div>
      <div style="flex:1;background:#2a2a3e;height:20px;border-radius:10px;overflow:hidden">
        <div :style="{width: progressPercent + '%', background: '#e94560', height: '20px', borderRadius: '10px', transition: 'width 0.3s'}"></div>
      </div>
    </div>
    <div style="color:#a8b2d1;font-size:14px">{{ progressStep }}</div>
  </div>

  <!-- 结果展示 -->
  <div v-if="result" style="margin-top:16px">
    <div class="card" style="margin-bottom:20px">
      <div class="card-title">回测结果</div>
      <div v-if="result.error" style="color:#f87171">{{ result.error }}</div>
      <div v-else class="grid grid-3" style="gap:8px">
        <div><span style="color:#5a6380">总收益：</span><span :style="{color: result.total_return > 0 ? '#4ade80' : '#f87171'}">{{ (result.total_return * 100).toFixed(2) }}%</span></div>
        <div><span style="color:#5a6380">年化收益：</span>{{ (result.annualized_return * 100).toFixed(2) }}%</div>
        <div><span style="color:#5a6380">最大回撤：</span><span style="color:#f87171">{{ (result.max_drawdown * 100).toFixed(2) }}%</span></div>
        <div><span style="color:#5a6380">夏普比率：</span>{{ result.sharpe }}</div>
        <div><span style="color:#5a6380">胜率：</span>{{ (result.win_rate * 100).toFixed(1) }}%</div>
        <div><span style="color:#5a6380">期末资金：</span>{{ result.final_value?.toLocaleString() }}</div>
      </div>
    </div>

    <!-- 收益曲线图 -->
    <div v-if="result.daily_nav" class="card">
      <div class="card-title">累计收益率曲线</div>
      <div ref="chartRef" style="width:100%;height:400px"></div>
    </div>
  </div>
</template>