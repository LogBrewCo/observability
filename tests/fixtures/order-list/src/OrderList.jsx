export function OrderList({ orders }) {
  return (
    <ul>
      {orders.map((order) => (
        <li key={order.id}>
          Order {order.number} for customer {order.customer.id}
        </li>
      ))}
    </ul>
  );
}
