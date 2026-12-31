from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import Field

from .auth import Name, Tenant, fail, one, rows, run
from .finance import pricing

router = APIRouter()


class Product(Name):
    sku: str = Field(min_length=1, max_length=80, pattern=r"\S")
    category: str = Field(min_length=1, max_length=100)
    starts: date
    acquisition: Decimal = Field(ge=0, decimal_places=2, max_digits=14)
    manufacturing: Decimal = Field(ge=0, decimal_places=2, max_digits=14)
    packaging: Decimal = Field(ge=0, decimal_places=2, max_digits=14)
    operational: Decimal = Field(ge=0, decimal_places=2, max_digits=14)
    tax: Decimal = Field(ge=0, lt=100, decimal_places=4)
    margin: Decimal = Field(ge=0, lt=100, decimal_places=4)
    price: Decimal = Field(gt=0, decimal_places=2, max_digits=14)
    rate: Decimal = Field(default=Decimal(0), ge=0, lt=100)
    fixed: Decimal = Field(default=Decimal(0), ge=0, decimal_places=2)

    def calculate(self):
        try:
            return pricing(
                self.acquisition + self.manufacturing + self.packaging + self.operational,
                self.rate + self.tax,
                self.margin,
                self.fixed,
                self.price,
            )
        except ValueError:
            fail("A soma de taxas e margem precisa ser inferior a 100%", 422)


@router.get("/products")
def products(t: Tenant = Depends()):
    return rows(
        t.db,
        "select p.name,p.category,h.* from products p join product_cost_history h on p.org=h.org and p.sku=h.sku where p.org=:o order by p.sku,h.starts desc",
        o=t.org,
    )


@router.post("/products")
def product(data: Product, simulate: bool = False, t: Tenant = Depends()):
    result = data.calculate()
    if simulate:
        return result
    t.write()
    run(
        t.db,
        "insert into products values(:o,:sku,:name,:category) on conflict(org,sku) do update set name=excluded.name,category=excluded.category",
        o=t.org,
        **data.model_dump(),
    )
    if not one(
        t.db,
        "insert into product_cost_history values(:o,:sku,:starts,:acquisition,:manufacturing,:packaging,:operational,:tax,:margin,:price) on conflict do nothing returning sku",
        o=t.org,
        **data.model_dump(),
    ):
        fail("Já existe um custo para a data", 409)
    t.audit("produto", data.sku)
    return result
