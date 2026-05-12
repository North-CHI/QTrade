import { io } from 'socket.io-client'

const socket = io('http://127.0.0.1:5000', { transports: ['websocket'] })

socket.on('connect', () => console.log('WS connected'))
socket.on('disconnect', () => console.log('WS disconnected'))

export function useWebSocket() {
  return { socket }
}