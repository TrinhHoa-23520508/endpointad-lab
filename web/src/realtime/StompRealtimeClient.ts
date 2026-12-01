import { Client, type StompSubscription } from '@stomp/stompjs';
import { getAccessToken, refreshSession } from '@/api/client';
import { reconnectDelayMs } from './backoff';
import { TopicRegistry } from './TopicRegistry';
import type { ConnectionStatus, MessageHandler, RealtimeClient } from './types';

function wsUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}/ws`;
}

/** STOMP qua WebSocket thuần tới /ws; token trong khung CONNECT; backoff 1–2–4–8…≤30 s */
export class StompRealtimeClient implements RealtimeClient {
  private readonly registry = new TopicRegistry();
  private readonly subs = new Map<string, StompSubscription>();
  private client: Client | null = null;
  private attempt = 0;
  private everConnected = false;

  start(): void {
    if (this.client) return;
    const client = new Client({
      brokerURL: wsUrl(),
      reconnectDelay: reconnectDelayMs(0),
      heartbeatIncoming: 10_000,
      heartbeatOutgoing: 10_000,
      beforeConnect: async () => {
        if (!getAccessToken()) await refreshSession();
        client.connectHeaders = { Authorization: `Bearer ${getAccessToken() ?? ''}` };
        this.registry.setStatus(this.everConnected ? 'reconnecting' : 'connecting');
      },
      onConnect: () => this.handleConnect(),
      onWebSocketClose: () => this.handleClose(),
    });
    this.client = client;
    client.activate();
  }

  stop(): void {
    const client = this.client;
    this.client = null;
    this.subs.clear();
    this.everConnected = false;
    this.attempt = 0;
    void client?.deactivate();
    this.registry.setStatus('idle');
  }

  subscribe(topic: string, handler: MessageHandler): () => void {
    if (this.registry.add(topic, handler)) this.stompSubscribe(topic);
    return () => {
      if (!this.registry.remove(topic, handler)) return;
      this.subs.get(topic)?.unsubscribe();
      this.subs.delete(topic);
    };
  }

  onStatusChange(listener: (status: ConnectionStatus) => void): () => void {
    return this.registry.onStatus(listener);
  }

  onReconnected(listener: () => void): () => void {
    return this.registry.onReconnected(listener);
  }

  private handleConnect(): void {
    const wasReconnect = this.everConnected;
    this.everConnected = true;
    this.attempt = 0;
    if (this.client) this.client.reconnectDelay = reconnectDelayMs(0);
    this.subs.clear();
    this.registry.topics().forEach((t) => this.stompSubscribe(t));
    this.registry.setStatus('connected');
    if (wasReconnect) this.registry.emitReconnected();
  }

  private handleClose(): void {
    if (!this.client) return;
    this.client.reconnectDelay = reconnectDelayMs(this.attempt);
    this.attempt += 1;
    this.subs.clear();
    this.registry.setStatus('reconnecting');
  }

  private stompSubscribe(topic: string): void {
    if (!this.client?.connected) return;
    const sub = this.client.subscribe(topic, (msg) => {
      try {
        this.registry.dispatch(topic, JSON.parse(msg.body));
      } catch {
        /* bỏ qua thông điệp hỏng */
      }
    });
    this.subs.set(topic, sub);
  }
}
