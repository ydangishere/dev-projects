import axios from 'axios'
import env from '@/config/env.config'

const axiosInstance = axios.create({ baseURL: env.API_HOST })

if (import.meta.env.VITE_DEMO === 'true') {
  // Static demo without a backend: the calls are answered in the browser, from sample data
  const demo = import(':demo-api').then(({ createDemoAdapter }) => createDemoAdapter(env.APP_TYPE))
  axiosInstance.defaults.adapter = async (config) => (await demo)(config)
}

export default axiosInstance
