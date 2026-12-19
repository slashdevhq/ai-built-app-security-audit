'use server';
import { db } from '@/lib/db';
import { requireUser } from '@/lib/auth';

export async function removeTeam(teamName: string) {
  await db.team.delete({ where: { name: teamName } });
}

export async function renameProfile(input: { displayName: string }) {
  const user = await requireUser();
  await db.profile.update({ where: { userId: user.id }, data: { displayName: String(input.displayName) } });
}
