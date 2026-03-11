"use client";

/**
 * Salary Structures page — /dashboard/compensation/structures
 * Lists all salary structures with CRUD.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { salaryStructuresApi } from "@/lib/api/compensation";
import type { SalaryStructureListItem } from "@/lib/types";
import { Plus } from "lucide-react";
import { toast } from "sonner";

export default function SalaryStructuresPage() {
  const [structures, setStructures] = useState<SalaryStructureListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadStructures();
  }, []);

  async function loadStructures() {
    setLoading(true);
    try {
      const data = await salaryStructuresApi.list();
      setStructures(data.results);
    } catch (err) {
      console.error("Failed to load structures", err);
      toast.error("Failed to load salary structures");
    } finally {
      setLoading(false);
    }
  }

  return (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold">Salary Structures</h1>
              <p className="text-sm text-muted-foreground">
                Define how CTC is split across components
              </p>
            </div>
            <Link href="/dashboard/compensation/structures/new">
              <Button>
                <Plus className="mr-2 h-4 w-4" />
                New Structure
              </Button>
            </Link>
          </div>

          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Code</TableHead>
                    <TableHead>Components</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Created</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {loading ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-center py-10 text-muted-foreground">
                        Loading...
                      </TableCell>
                    </TableRow>
                  ) : structures.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-center py-10 text-muted-foreground">
                        No salary structures yet
                      </TableCell>
                    </TableRow>
                  ) : (
                    structures.map((s) => (
                      <TableRow key={s.id}>
                        <TableCell>
                          <Link
                            href={`/dashboard/compensation/structures/${s.id}`}
                            className="font-medium text-primary hover:underline"
                          >
                            {s.name}
                          </Link>
                        </TableCell>
                        <TableCell className="font-mono text-sm">{s.code}</TableCell>
                        <TableCell>{s.line_count} components</TableCell>
                        <TableCell>
                          <Badge
                            variant="secondary"
                            className={
                              s.is_active
                                ? "bg-green-100 text-green-800"
                                : "bg-gray-100 text-gray-800"
                            }
                          >
                            {s.is_active ? "Active" : "Inactive"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {new Date(s.created_at).toLocaleDateString()}
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
  );
}
