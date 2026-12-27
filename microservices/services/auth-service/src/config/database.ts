// Load .env before the pool below reads process.env
import 'dotenv/config';
import { Pool } from 'pg';

if (!process.env.DB_PASSWORD) {
  throw new Error('DB_PASSWORD is required. For local development, copy .env.example to .env');
}

// PostgreSQL connection pool
export const pool = new Pool({
  host: process.env.DB_HOST || 'localhost',
  port: parseInt(process.env.DB_PORT || '5432'),
  database: process.env.DB_NAME || 'auth_db',
  user: process.env.DB_USER || 'admin',
  password: process.env.DB_PASSWORD,
  max: 20,
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 2000,
});

/**
 * Test database connection
 */
export async function dbConnect(): Promise<void> {
  try {
    const client = await pool.connect();
    await client.query('SELECT NOW()');
    client.release();
  } catch (error) {
    throw new Error(`Database connection failed: ${error}`);
  }
}
