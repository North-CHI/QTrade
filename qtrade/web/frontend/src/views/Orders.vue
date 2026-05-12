<script setup>
import { ref, onMounted } from 'vue'

const orders = ref([])
const form = ref({ symbol: 'SZ000001', direction: 'buy', volume: 1000, price: 0 })
const msg = ref('')

const dirLabel = { buy: '买入', sell: '卖出' }
const statusLabel = { filled: '已成交', rejected: '已拒绝', pending: '待处理', submitted: '已提交', partial_filled: '部分成交', cancelled: '已撤销' }

async function fetchOrders() {
  const res = await fetch('/api/orders')
  orders.value = await res.json()
}

async function submitOrder() {
  const res = await fetch('/api/order', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
  })
  const data = await res.json()
  msg.value = `订单 ${data.order_id}: ${statusLabel[data.status] || data.status}${data.reason ? ' - ' + data.reason : ''}`
  fetchOrders()
}

onMounted(() => { fetchOrders() })
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">订单管理</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">新建订单</div>
    <div class="grid grid-4">
      <div>
        <label style="color:#5a6380;font-size:12px">股票代码</label>
        <input v-model="form.symbol" />
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">方向</label>
        <select v-model="form.direction">
          <option value="buy">买入</option>
          <option value="sell">卖出</option>
        </select>
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">数量</label>
        <input v-model.number="form.volume" type="number" />
      </div>
      <div style="display:flex;align-items:flex-end">
        <button class="btn" @click="submitOrder" style="width:100%">提交</button>
      </div>
    </div>
    <p v-if="msg" style="margin-top:12px;color:#e6f1ff;font-size:13px">{{ msg }}</p>
  </div>

  <div class="card">
    <div class="card-title">全部订单</div>
    <table v-if="orders.length">
      <thead><tr><th>订单号</th><th>代码</th><th>方向</th><th>数量</th><th>成交数</th><th>成交价</th><th>状态</th></tr></thead>
      <tbody>
        <tr v-for="o in orders" :key="o.order_id">
          <td>{{ o.order_id }}</td><td>{{ o.symbol }}</td>
          <td :class="o.direction === 'buy' ? 'tag-buy' : 'tag-sell'">{{ dirLabel[o.direction] || o.direction }}</td>
          <td>{{ o.volume }}</td><td>{{ o.filled_volume }}</td>
          <td>{{ o.filled_price?.toFixed(2) }}</td>
          <td :class="'tag-' + o.status">{{ statusLabel[o.status] || o.status }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else style="text-align:center;color:#5a6380;padding:24px">暂无订单</p>
  </div>
</template>