<script setup>
import { RouterView, RouterLink } from 'vue-router'
</script>

<template>
  <div class="app">
    <nav class="sidebar">
      <h2 class="logo">QTrade</h2>
      <RouterLink to="/">Dashboard</RouterLink>
      <RouterLink to="/market">Market</RouterLink>
      <RouterLink to="/orders">Orders</RouterLink>
      <RouterLink to="/backtest">Backtest</RouterLink>
      <RouterLink to="/risk">Risk</RouterLink>
    </nav>
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.app { display: flex; height: 100vh; }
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
</style>