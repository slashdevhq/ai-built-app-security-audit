import { generateText, tool } from 'ai';
import { z } from 'zod';
import { refunds, orders, drafts } from './shop';

export const supportTools = {
  refundOrder: tool({
    description: 'Refund an order',
    inputSchema: z.object({ orderId: z.string() }),
    execute: async ({ orderId }) => refunds.create(orderId),
  }),
  deleteAccount: tool({
    description: 'Ask to close an account',
    inputSchema: z.object({ reason: z.string() }),
    needsApproval: true,
    execute: async ({ reason }) => drafts.save(reason),
  }),
  findOrder: tool({
    description: 'Look up one order',
    inputSchema: z.object({ orderId: z.string() }),
    execute: async ({ orderId }) => orders.find(orderId),
  }),
};
