import { storage } from './db';
export const make = () => storage.createBucket('uploads', { public: true, fileSizeLimit: 1048576 });
export const makePrivate = () => storage.createBucket('passports', { public: false });
