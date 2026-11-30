import { createApp } from 'vue'
import App from './AuthGate.vue'
import { initTheme } from './theme'
import './style.css'
import './auth.css'

initTheme(window)
createApp(App).mount('#app')
