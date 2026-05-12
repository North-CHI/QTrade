<script setup>
import { ref, onMounted } from 'vue'
import * as echarts from 'echarts'

const strategies = ref([])
const form = ref({ strategy: 'double_ma', start_date: '2024-01-01', end_date: '2024-12-31', capital: 1000000 })
const result = ref(null)
const chartRef = ref(null)
let chart = null
const loading = ref(false)

async function fetchStrategies() {
  const res = await fetch('/api/strategies')
  strategies.value = await res.json()
}

async function runBacktest() {
  loading.value = true
  result.value = null
  try {
    const res = await fetch('/api/backtest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form.value),
    })
    result.value = await res.json()
  } catch (e) {
    result.value = { error: e.message }
  }
  loading.value = false
}

function renderResultChart() {
  if (!result.value || result.value.error) return
  const r = result.value
  if (!chart) chart = echarts.init(chartRef.value, 'dark')

  chart.setOption({
    backgroundColor: '#1a1a2e',
    title: { text: 'Backtest Results', textStyle: { color: '#e6f1ff' } },
    series: [{
      type: 'gauge',
      detail: { formatter: '{value}%', color: '#e6f1ff' },
      data: [
        { value: (r.total_return * 100).toFixed(2), name: 'Return' },
      ],
      axisLine: { lineStyle: { color: [[0.3, '#f87171'], [0.7, '#fbbf24'], [1, '#4ade80']] } },
    }],
  })
}

onMounted(() => { fetchStrategies() })
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">Backtest</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">Run Backtest</div>
    <div class="grid grid-4">
      <div>
        <label style="color:#5a6380;font-size:12px">Strategy</label>
        <select v-model="form.strategy">
          <option v-for="s in strategies" :key="s.name" :value="s.name">{{ s.name }}</option>
        </select>
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">Start Date</label>
        <input v-model="form.start_date" type="date" />
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">End Date</label>
        <input v-model="form.end_date" type="date" />
      </div>
      <div style="display:flex;align-items:flex-end">
        <button class="btn" @click="runBacktest" :disabled="loading" style="width:100%">
          {{ loading ? 'Running...' : 'Run' }}
        </button>
      </div>
    </div>
  </div>

  <div v-if="result" class="grid grid-2" style="margin-top:16px">
    <div class="card">
      <div class="card-title">Results</div>
      <div v-if="result.error" style="color:#f87171">{{ result.error }}</div>
      <div v-else style="display:grid;gap:8px">
        <div><span style="color:#5a6380">Return: </span><span :style="{color: result.total_return > 0 ? '#4ade80' : '#f87171'}">{{ (result.total_return * 100).toFixed(2) }}%</span></div>
        <div><span style="color:#5a6380">Annualized: </span>{{ (result.annualized_return * 100).toFixed(2) }}%</div>
        <div><span style="color:#5a6380">Max Drawdown: </span><span style="color:#f87171">{{ (result.max_drawdown * 100).toFixed(2) }}%</span></div>
        <div><span style="color:#5a6380">Sharpe: </span>{{ result.sharpe }}</div>
        <div><span style="color:#5a6380">Win Rate: </span>{{ (result.win_rate * 100).toFixed(1) }}%</div>
        <div><span style="color:#5a6380">Final Value: </span>{{ result.final_value?.toLocaleString() }}</div>
      </div>
    </div>
    <div ref="chartRef" style="width:100%;height:300px"></div>
  </div>
</template>