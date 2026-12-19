import { createClient } from '@supabase/supabase-js';
const url = import.meta.env.VITE_SUPABASE_URL;
export const db = createClient(url, import.meta.env.VITE_SUPABASE_SERVICE_ROLE_KEY);
