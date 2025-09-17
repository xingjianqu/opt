import { createApp } from 'vue'
import App from './App.vue'
import router from './router/index.js'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'


import VueECharts from 'vue-echarts'
import axios from 'axios'
axios.defaults.baseURL = import.meta.env.VITE_API_BASE || '/analysis'
const app = createApp(App)
app.use(ElementPlus)

// 注册全局组件
app.component('v-chart', VueECharts)
app.use(router)
app.mount('#app')
