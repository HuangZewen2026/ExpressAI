import express from 'express';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { SSEServerTransport } from '@modelcontextprotocol/sdk/server/sse.js';
import { z } from 'zod';
import cors from 'cors';

const app = express();

// Allow Dify to connect (configure CORS as needed)
app.use(cors());

// Initialize MCP Server
const server = new McpServer({
  name: "Express MCP Server",
  version: "1.0.0",
});

// --- Register Tools ---

// Example Tool: Calculate Sum
server.tool(
  "calculate_sum",
  "Calculates the sum of two numbers. Use this to demonstrate number addition.",
  {
    a: z.number().describe("The first number"),
    b: z.number().describe("The second number"),
  },
  async ({ a, b }) => {
    const sum = a + b;
    console.log(`Executing calculate_sum: ${a} + ${b} = ${sum}`);
    return {
      content: [
        {
          type: "text",
          text: String(sum),
        },
      ],
    };
  }
);

// Placeholder for more business logic
// server.tool("your_tool_name", "description", { ...schema }, async (args) => { ... });

// --- SSE Transport Setup ---

// We will store the transport to handle incoming messages
let transport: SSEServerTransport | null = null;

app.get('/sse', async (req, res) => {
  console.log("New SSE connection requested");
  
  // Create a new transport for this connection
  // The first argument is the endpoint where clients should send messages (POST)
  transport = new SSEServerTransport("/message", res);
  
  try {
    await server.connect(transport);
    console.log("MCP Server connected to client via SSE");
  } catch (err) {
    console.error("Error connecting MCP server:", err);
    res.status(500).send("Failed to connect MCP server");
  }
  
  // Clean up when connection closes
  req.on('close', () => {
    console.log("SSE connection closed");
    // server.disconnect(transport); // If supported/needed
    transport = null;
  });
});

app.post('/message', async (req, res) => {
  if (!transport) {
    console.warn("Received message but no active transport");
    res.status(400).send("No active connection");
    return;
  }
  
  try {
    // Check if the request has a body already parsed (if express.json() was used elsewhere)
    // The SDK expects to handle the request stream usually.
    await transport.handlePostMessage(req, res);
  } catch (err) {
    console.error("Error handling message:", err);
    res.status(500).send("Internal Server Error");
  }
});

const PORT = 3000;
app.listen(PORT, () => {
  console.log(`MCP Server running on port ${PORT}`);
  console.log(`SSE Endpoint: http://localhost:${PORT}/sse`);
  console.log(`Message Endpoint: http://localhost:${PORT}/message`);
});
