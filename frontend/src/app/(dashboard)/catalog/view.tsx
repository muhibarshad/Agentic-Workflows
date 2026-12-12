"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Minus, Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, PageHeader, StatusBadge, Table, Td, formatMoney } from "@/components/aos/ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { get, post } from "@/lib/aos/client";
import type { Page, Product } from "@/lib/aos/types";

export function CatalogView() {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const products = useQuery({
    queryKey: ["products", q],
    queryFn: () => get<Page<Product>>(`api/products?limit=200${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  });
  const create = useMutation({
    mutationFn: (body: Record<string, unknown>) => post<Product>("api/products", body),
    onSuccess: () => {
      toast.success("Product added");
      qc.invalidateQueries({ queryKey: ["products"] });
    },
  });
  const stock = useMutation({
    mutationFn: ({ id, delta }: { id: string; delta: number }) => post<Product>(`api/products/${id}/stock`, { delta }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["products"] }),
    onError: (e) => toast.error(e.message),
  });

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const f = Object.fromEntries(new FormData(event.currentTarget));
    create.mutate(
      {
        name: f.name,
        sku: f.sku || null,
        category: f.category || null,
        price: f.price,
        cost: f.cost || "0",
        stock_quantity: Number(f.stock || 0),
        reorder_level: Number(f.reorder || 10),
      },
      { onSuccess: () => (event.target as HTMLFormElement).reset() },
    );
  }

  return (
    <div>
      <PageHeader title="Catalog & inventory" description="Products the agents can sell, with live margin and stock signals." />
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Add product</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid grid-cols-2 gap-3 md:grid-cols-7">
            <div className="col-span-2 grid gap-1"><Label htmlFor="name">Name</Label><Input id="name" name="name" required /></div>
            <div className="grid gap-1"><Label htmlFor="sku">SKU</Label><Input id="sku" name="sku" /></div>
            <div className="grid gap-1"><Label htmlFor="category">Category</Label><Input id="category" name="category" /></div>
            <div className="grid gap-1"><Label htmlFor="price">Price</Label><Input id="price" name="price" type="number" min="0" step="0.01" required /></div>
            <div className="grid gap-1"><Label htmlFor="cost">Cost</Label><Input id="cost" name="cost" type="number" min="0" step="0.01" /></div>
            <div className="grid gap-1"><Label htmlFor="stock">Stock</Label><Input id="stock" name="stock" type="number" min="0" /></div>
            <input type="hidden" name="reorder" value="10" />
            <div className="col-span-2 flex items-end md:col-span-7">
              <Button type="submit" disabled={create.isPending}>Add product</Button>
              {create.error && <span className="ml-3 text-sm text-destructive">{create.error.message}</span>}
            </div>
          </form>
        </CardContent>
      </Card>

      <Input className="mb-3 max-w-xs" placeholder="Search products…" value={q} onChange={(e) => setQ(e.target.value)} />
      {products.isLoading && <Loading />}
      {products.error && <ErrorNote error={products.error} />}
      {products.data?.items.length === 0 && <Empty>No products yet — add one above or run the Setup wizard.</Empty>}
      {products.data && products.data.items.length > 0 && (
        <Table head={["Product", "SKU", "Price", "Margin", "Stock", ""]}>
          {products.data.items.map((p) => (
            <tr key={p.id}>
              <Td>
                <p className="font-medium">{p.name}</p>
                <p className="text-xs text-muted-foreground">{p.category ?? "—"}</p>
              </Td>
              <Td className="font-mono text-xs">{p.sku ?? "—"}</Td>
              <Td>{formatMoney(p.price, p.currency ?? "PKR")}</Td>
              <Td>{p.margin_percent != null ? `${Number(p.margin_percent).toFixed(0)}%` : "—"}</Td>
              <Td>
                <span className="tabular-nums">{p.stock_quantity}</span>{" "}
                {p.is_low_stock && <StatusBadge value="low stock" />}
              </Td>
              <Td className="whitespace-nowrap text-right">
                <Button size="icon-sm" variant="ghost" aria-label="Remove one" onClick={() => stock.mutate({ id: p.id, delta: -1 })}>
                  <Minus className="size-3" />
                </Button>
                <Button size="icon-sm" variant="ghost" aria-label="Restock 10" onClick={() => stock.mutate({ id: p.id, delta: 10 })}>
                  <Plus className="size-3" />
                </Button>
              </Td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}
