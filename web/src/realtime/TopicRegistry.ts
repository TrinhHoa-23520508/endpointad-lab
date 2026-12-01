import type { ConnectionStatus, MessageHandler } from './types';

/** Quản lý handler theo topic và listener trạng thái – dùng chung cho client thật và mock */
export class TopicRegistry {
  private readonly handlers = new Map<string, Set<MessageHandler>>();
  private readonly statusListeners = new Set<(s: ConnectionStatus) => void>();
  private readonly reconnectListeners = new Set<() => void>();
  status: ConnectionStatus = 'idle';

  add(topic: string, handler: MessageHandler): boolean {
    let set = this.handlers.get(topic);
    const isNewTopic = !set;
    if (!set) {
      set = new Set();
      this.handlers.set(topic, set);
    }
    set.add(handler);
    return isNewTopic;
  }

  remove(topic: string, handler: MessageHandler): boolean {
    const set = this.handlers.get(topic);
    if (!set) return false;
    set.delete(handler);
    if (set.size > 0) return false;
    this.handlers.delete(topic);
    return true;
  }

  topics(): string[] {
    return [...this.handlers.keys()];
  }

  dispatch(topic: string, body: unknown): void {
    this.handlers.get(topic)?.forEach((h) => h(body));
  }

  setStatus(status: ConnectionStatus): void {
    this.status = status;
    this.statusListeners.forEach((l) => l(status));
  }

  onStatus(listener: (s: ConnectionStatus) => void): () => void {
    this.statusListeners.add(listener);
    listener(this.status);
    return () => this.statusListeners.delete(listener);
  }

  onReconnected(listener: () => void): () => void {
    this.reconnectListeners.add(listener);
    return () => this.reconnectListeners.delete(listener);
  }

  emitReconnected(): void {
    this.reconnectListeners.forEach((l) => l());
  }
}
