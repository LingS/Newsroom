import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import WelcomeView from './views/WelcomeView.vue'
import AuthView from './views/AuthView.vue'
import TaskListView from './views/TaskListView.vue'
import TaskCreateView from './views/TaskCreateView.vue'
import TaskDetailView from './views/TaskDetailView.vue'
import ArticleWorkbench from './views/ArticleWorkbench.vue'
import MaterialsWorkbench from './views/MaterialsWorkbench.vue'
import { getAccessToken, restoreSession } from './api/session'
import './styles.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: WelcomeView },
    { path: '/welcome', redirect: '/' },
    { path: '/auth', redirect: '/login' },
    { path: '/login', component: AuthView },
    { path: '/register', component: AuthView },
    { path: '/change-password', component: AuthView },
    { path: '/tasks', component: TaskListView },
    { path: '/tasks/new', component: TaskCreateView },
    { path: '/tasks/:taskId/article', component: ArticleWorkbench },
    { path: '/tasks/:taskId', component: TaskDetailView },
    { path: '/materials', component: MaterialsWorkbench },
  ],
})

router.beforeEach(async to => {
  if (to.path.startsWith('/tasks') || to.path === '/materials' || to.path === '/change-password') {
    const authenticated = Boolean(getAccessToken()) || await restoreSession()
    if (!authenticated) return '/login'
  }
  return true
})

createApp(App).use(router).mount('#app')
