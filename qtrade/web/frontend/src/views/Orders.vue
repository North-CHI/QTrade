<script setup>
import { ref, onMounted } from 'vue'

const orders = ref([])
const form = ref({ symbol: 'SZ000001', direction: 'buy', volume: 1000, price: 0 })
const msg = ref('')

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
  msg.value = `Order ${data.order_id}: ${data.status}${data.reason ? ' - ' + data.reason : ''}`
  fetchOrders()
}

onMounted(() => { fetchOrders() })
</script>

<template>
  <h2 style="color:#e6f1ff;margin-bottom:20px">Orders</h2>

  <div class="card" style="margin-bottom:20px">
    <div class="card-title">New Order</div>
    <div class="grid grid-4">
      <div>
        <label style="color:#5a6380;font-size:12px">Symbol</label>
        <input v-model="form.symbol" />
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">Direction</label>
        <select v-model="form.direction">
          <option value="buy">Buy</option>
          <option value="sell">Sell</option>
        </select>
      </div>
      <div>
        <label style="color:#5a6380;font-size:12px">Volume</label>
        <input v-model.number="form.volume" type="number" />
      </div>
      <div style="display:flex;align-items:flex-end">
        <button class="btn" @click="submitOrder" style="width:100%">Submit</button>
      </div>
    </div>
    <p v-if="msg" style="margin-top:12px;color:#e6f1ff;font-size:13px">{{ msg }}</p>
  </div>

  <div class="card">
    <div class="card-title">All Orders</div>
    <table v-if="orders.length">
      <thead><tr><th>ID</th><th>Symbol</th><th>Dir</th><th>Vol</th><th>Filled</th><th>Price</th><th>Status</th></tr></thead>
      <tbody>
        <tr v-for="o in orders" :key="o.order_id">
          <td>{{ o.order_id }}</td><td>{{ o.symbol }}</td>
          <td :class="o.direction === 'buy' ? 'tag-buy' : 'tag-sell'">{{ o.direction }}</td>
          <td>{{ o.volume }}</td><td>{{ o.filled_volume }}</td>
          <td>{{ o.filled_price?.toFixed(2) }}</td>
          <td :class="'tag-' + o.status">{{ o.status }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else style="text-align:center;color:#5a6380;padding:24px">No orders</p>
  </div>
</template>