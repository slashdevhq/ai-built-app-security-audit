'use client';

export function AdminMenu({ user }: { user: { isAdmin: boolean } }) {
  return user.isAdmin ? <a href="/admin/export">Export customers</a> : null;
}
