"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  AdminMentor,
  AdminUser,
  AdminUserDetail,
  AssignmentCreateRequest,
  CheckIn,
  FollowUpNote,
  MentorAssignment,
  MentorCreateRequest,
  MentorCreated,
  Paged,
} from "./api";
import {
  assignMentor,
  createMentor,
  endAssignment,
  fetchAdminFollowUps,
  fetchAdminMentors,
  fetchAdminUser,
  fetchAdminUserCheckins,
  fetchAdminUsers,
} from "./api";

const USERS_KEY = ["admin", "users"] as const;
const MENTORS_KEY = ["admin", "mentors"] as const;

export function useAdminUsers(params?: { role?: string; mentor?: string }) {
  return useQuery<Paged<AdminUser>>({
    queryKey: [...USERS_KEY, params?.role ?? "", params?.mentor ?? ""],
    queryFn: () => fetchAdminUsers(params),
  });
}

export function useAdminMentors() {
  return useQuery<Paged<AdminMentor>>({
    queryKey: MENTORS_KEY,
    queryFn: fetchAdminMentors,
  });
}

export function useAdminUser(id: string) {
  return useQuery<AdminUserDetail>({
    queryKey: [...USERS_KEY, "detail", id],
    queryFn: () => fetchAdminUser(id),
    enabled: Boolean(id),
  });
}

export function useAdminUserCheckins(id: string) {
  return useQuery<Paged<CheckIn>>({
    queryKey: [...USERS_KEY, "checkins", id],
    queryFn: () => fetchAdminUserCheckins(id),
    enabled: Boolean(id),
  });
}

export function useAdminUserFollowUps(id: string) {
  return useQuery<Paged<FollowUpNote>>({
    queryKey: [...USERS_KEY, "followups", id],
    queryFn: () => fetchAdminFollowUps(id),
    enabled: Boolean(id),
  });
}

function useInvalidateAdmin() {
  const queryClient = useQueryClient();
  return () => {
    queryClient.invalidateQueries({ queryKey: USERS_KEY });
    queryClient.invalidateQueries({ queryKey: MENTORS_KEY });
  };
}

export function useCreateMentor() {
  const invalidate = useInvalidateAdmin();
  return useMutation<MentorCreated, Error, MentorCreateRequest>({
    mutationFn: createMentor,
    onSuccess: invalidate,
  });
}

export function useAssignMentor() {
  const invalidate = useInvalidateAdmin();
  return useMutation<MentorAssignment, Error, AssignmentCreateRequest>({
    mutationFn: assignMentor,
    onSuccess: invalidate,
  });
}

export function useEndAssignment() {
  const invalidate = useInvalidateAdmin();
  return useMutation<{ ended: boolean }, Error, string>({
    mutationFn: endAssignment,
    onSuccess: invalidate,
  });
}
