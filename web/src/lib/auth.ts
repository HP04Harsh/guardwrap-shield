import crypto from "crypto";
import fs from "fs";
import path from "path";
import { cookies } from "next/headers";

export interface PublicUser {
  id: string;
  name: string;
  email: string;
  role: "admin";
  createdAt: string;
}

interface StoredUser extends PublicUser {
  passwordHash: string;
}

const DATA_DIR = path.join(process.cwd(), ".data");
const AUTH_FILE = path.join(DATA_DIR, "auth.json");
const SECRET_FILE = path.join(DATA_DIR, "secret.key");
export const SESSION_COOKIE = "gw_session";
const SESSION_TTL_MS = 7 * 24 * 60 * 60 * 1000;

function ensureDataDir(): void {
  if (!fs.existsSync(DATA_DIR)) {
    fs.mkdirSync(DATA_DIR, { recursive: true });
  }
}

function getSecret(): string {
  ensureDataDir();
  if (fs.existsSync(SECRET_FILE)) {
    return fs.readFileSync(SECRET_FILE, "utf-8").trim();
  }
  const secret = crypto.randomBytes(32).toString("hex");
  fs.writeFileSync(SECRET_FILE, secret, { encoding: "utf-8", mode: 0o600 });
  return secret;
}

function readUsers(): StoredUser[] {
  if (!fs.existsSync(AUTH_FILE)) {
    return [];
  }
  try {
    const raw = fs.readFileSync(AUTH_FILE, "utf-8");
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeUsers(users: StoredUser[]): void {
  ensureDataDir();
  fs.writeFileSync(AUTH_FILE, JSON.stringify(users, null, 2), "utf-8");
}

function hashPassword(password: string): string {
  const salt = crypto.randomBytes(16).toString("hex");
  const derived = crypto.scryptSync(password, salt, 64).toString("hex");
  return `${salt}:${derived}`;
}

function verifyPassword(password: string, storedHash: string): boolean {
  const [salt, originalHex] = storedHash.split(":");
  if (!salt || !originalHex) return false;
  const derived = crypto.scryptSync(password, salt, 64);
  const original = Buffer.from(originalHex, "hex");
  return derived.length === original.length && crypto.timingSafeEqual(derived, original);
}

function toPublicUser(user: StoredUser): PublicUser {
  return {
    id: user.id,
    name: user.name,
    email: user.email,
    role: user.role,
    createdAt: user.createdAt,
  };
}

export function hasAnyAccount(): boolean {
  return readUsers().length > 0;
}

export function createFirstAccount(name: string, email: string, password: string): PublicUser {
  const users = readUsers();
  if (users.length > 0) {
    throw new Error("Admin account already exists. Please sign in.");
  }

  const newUser: StoredUser = {
    id: crypto.randomUUID(),
    name: name.trim(),
    email: email.trim().toLowerCase(),
    role: "admin",
    passwordHash: hashPassword(password),
    createdAt: new Date().toISOString(),
  };

  writeUsers([newUser]);
  return toPublicUser(newUser);
}

export function authenticateUser(email: string, password: string): PublicUser | null {
  const normalized = email.trim().toLowerCase();
  const user = readUsers().find((u) => u.email === normalized);
  if (!user || !verifyPassword(password, user.passwordHash)) {
    return null;
  }
  return toPublicUser(user);
}

export function signSessionToken(user: PublicUser): string {
  const payload = Buffer.from(
    JSON.stringify({ user, exp: Date.now() + SESSION_TTL_MS }),
    "utf-8"
  ).toString("base64url");
  const sig = crypto
    .createHmac("sha256", getSecret())
    .update(payload)
    .digest("base64url");
  return `${payload}.${sig}`;
}

export function verifySessionToken(token: string | undefined): PublicUser | null {
  if (!token) return null;
  const [payload, sig] = token.split(".");
  if (!payload || !sig) return null;

  const expectedSig = crypto
    .createHmac("sha256", getSecret())
    .update(payload)
    .digest("base64url");

  const sigBuf = Buffer.from(sig);
  const expectedBuf = Buffer.from(expectedSig);
  if (sigBuf.length !== expectedBuf.length || !crypto.timingSafeEqual(sigBuf, expectedBuf)) {
    return null;
  }

  try {
    const decoded = JSON.parse(Buffer.from(payload, "base64url").toString("utf-8"));
    if (!decoded.exp || Date.now() > decoded.exp || !decoded.user) {
      return null;
    }
    return decoded.user as PublicUser;
  } catch {
    return null;
  }
}

export async function getSessionUser(): Promise<PublicUser | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  return verifySessionToken(token);
}
