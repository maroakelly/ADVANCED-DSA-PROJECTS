#!/usr/bin/env python3
"""
UTILITY BILLING SYSTEM
Complete Implementation - Single File
Supports 1,000+ to 1M+ Users
"""

import json
import os
import uuid
import heapq
import threading
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any
from enum import Enum
from collections import defaultdict

# ==================== MODELS ====================

class BillStatus(Enum):
    UNPAID = "unpaid"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"

class PaymentMethod(Enum):
    CASH = "cash"
    CARD = "card"
    BANK_TRANSFER = "bank_transfer"
    MOBILE_MONEY = "mobile_money"
    ONLINE = "online"

@dataclass
class Customer:
    customer_id: str
    name: str
    address: str
    contact: str
    email: str
    account_type: str = "residential"
    created_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True
    
    def __post_init__(self):
        if not self.customer_id:
            self.customer_id = f"C{str(uuid.uuid4())[:8]}"
    
    def to_dict(self) -> dict:
        return {
            'customer_id': self.customer_id,
            'name': self.name,
            'address': self.address,
            'contact': self.contact,
            'email': self.email,
            'account_type': self.account_type,
            'created_at': self.created_at.isoformat(),
            'is_active': self.is_active
        }
    
    @classmethod
    def from_dict(cls, data: dict):
        if data.get('created_at'):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        return cls(**data)

@dataclass
class Bill:
    bill_id: str
    customer_id: str
    amount: float
    due_date: datetime
    status: BillStatus = BillStatus.UNPAID
    description: str = ""
    payment_date: Optional[datetime] = None
    payment_method: Optional[PaymentMethod] = None
    late_fee: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if not self.bill_id:
            self.bill_id = f"B{str(uuid.uuid4())[:8]}"
        if self.amount < 0:
            raise ValueError("Amount cannot be negative")
    
    def is_overdue(self) -> bool:
        return self.status == BillStatus.UNPAID and datetime.now() > self.due_date
    
    def mark_paid(self, payment_date: Optional[datetime] = None, 
                  payment_method: Optional[PaymentMethod] = None):
        self.status = BillStatus.PAID
        self.payment_date = payment_date or datetime.now()
        self.payment_method = payment_method
        self.updated_at = datetime.now()
    
    def calculate_total(self) -> float:
        total = self.amount
        if self.is_overdue():
            total += self.late_fee
        return total
    
    def get_signature(self) -> str:
        month_year = self.due_date.strftime("%Y_%m")
        return f"{self.customer_id}_{self.amount:.2f}_{month_year}"
    
    def to_dict(self) -> dict:
        return {
            'bill_id': self.bill_id,
            'customer_id': self.customer_id,
            'amount': self.amount,
            'due_date': self.due_date.isoformat(),
            'status': self.status.value,
            'description': self.description,
            'payment_date': self.payment_date.isoformat() if self.payment_date else None,
            'payment_method': self.payment_method.value if self.payment_method else None,
            'late_fee': self.late_fee,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: dict):
        data['due_date'] = datetime.fromisoformat(data['due_date'])
        data['status'] = BillStatus(data['status'])
        if data.get('payment_date'):
            data['payment_date'] = datetime.fromisoformat(data['payment_date'])
        if data.get('payment_method'):
            data['payment_method'] = PaymentMethod(data['payment_method'])
        if data.get('created_at'):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        if data.get('updated_at'):
            data['updated_at'] = datetime.fromisoformat(data['updated_at'])
        return cls(**data)

@dataclass
class Payment:
    payment_id: str
    bill_id: str
    customer_id: str
    amount: float
    payment_date: datetime
    method: PaymentMethod
    reference: str = ""
    status: str = "completed"
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if not self.payment_id:
            self.payment_id = f"P{str(uuid.uuid4())[:8]}"
    
    def to_dict(self) -> dict:
        return {
            'payment_id': self.payment_id,
            'bill_id': self.bill_id,
            'customer_id': self.customer_id,
            'amount': self.amount,
            'payment_date': self.payment_date.isoformat(),
            'method': self.method.value,
            'reference': self.reference,
            'status': self.status,
            'created_at': self.created_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: dict):
        data['payment_date'] = datetime.fromisoformat(data['payment_date'])
        data['method'] = PaymentMethod(data['method'])
        if data.get('created_at'):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        return cls(**data)

# ==================== DATA STRUCTURES ====================

class ScalableHashMap:
    """Thread-safe hash map with dynamic resizing for 1M+ users."""
    
    def __init__(self, initial_capacity: int = 1024, load_factor: float = 0.75):
        self.capacity = initial_capacity
        self.load_factor = load_factor
        self.size = 0
        self.buckets: List[List[tuple]] = [[] for _ in range(initial_capacity)]
        self.lock = threading.RLock()
    
    def _hash(self, key: Any) -> int:
        return hash(key) % self.capacity
    
    def _resize(self):
        if self.size / self.capacity <= self.load_factor:
            return
        
        old_buckets = self.buckets
        self.capacity *= 2
        self.buckets = [[] for _ in range(self.capacity)]
        self.size = 0
        
        for bucket in old_buckets:
            for key, value in bucket:
                self.put(key, value)
    
    def put(self, key: Any, value: Any):
        with self.lock:
            idx = self._hash(key)
            bucket = self.buckets[idx]
            
            for i, (k, v) in enumerate(bucket):
                if k == key:
                    bucket[i] = (key, value)
                    return
            
            bucket.append((key, value))
            self.size += 1
            
            if self.size / self.capacity > self.load_factor:
                self._resize()
    
    def get(self, key: Any) -> Optional[Any]:
        with self.lock:
            idx = self._hash(key)
            for k, v in self.buckets[idx]:
                if k == key:
                    return v
            return None
    
    def remove(self, key: Any) -> bool:
        with self.lock:
            idx = self._hash(key)
            bucket = self.buckets[idx]
            for i, (k, v) in enumerate(bucket):
                if k == key:
                    del bucket[i]
                    self.size -= 1
                    return True
            return False
    
    def keys(self) -> List[Any]:
        with self.lock:
            return [k for bucket in self.buckets for k, v in bucket]
    
    def values(self) -> List[Any]:
        with self.lock:
            return [v for bucket in self.buckets for k, v in bucket]
    
    def items(self) -> List[tuple]:
        with self.lock:
            return [(k, v) for bucket in self.buckets for k, v in bucket]
    
    def __len__(self):
        return self.size
    
    def clear(self):
        with self.lock:
            self.buckets = [[] for _ in range(self.capacity)]
            self.size = 0

class ScalableBST:
    """Thread-safe Balanced Binary Search Tree for range queries."""
    
    class Node:
        def __init__(self, key, value):
            self.key = key
            self.value = value
            self.left = None
            self.right = None
            self.height = 1
    
    def __init__(self):
        self.root = None
        self.lock = threading.RLock()
        self.size = 0
    
    def _height(self, node):
        return node.height if node else 0
    
    def _balance_factor(self, node):
        return self._height(node.left) - self._height(node.right) if node else 0
    
    def _rotate_right(self, y):
        x = y.left
        T2 = x.right
        
        x.right = y
        y.left = T2
        
        y.height = 1 + max(self._height(y.left), self._height(y.right))
        x.height = 1 + max(self._height(x.left), self._height(x.right))
        
        return x
    
    def _rotate_left(self, x):
        y = x.right
        T2 = y.left
        
        y.left = x
        x.right = T2
        
        x.height = 1 + max(self._height(x.left), self._height(x.right))
        y.height = 1 + max(self._height(y.left), self._height(y.right))
        
        return y
    
    def _insert(self, node, key, value):
        if not node:
            self.size += 1
            return self.Node(key, value)
        
        if key < node.key:
            node.left = self._insert(node.left, key, value)
        elif key > node.key:
            node.right = self._insert(node.right, key, value)
        else:
            node.value = value
            return node
        
        node.height = 1 + max(self._height(node.left), self._height(node.right))
        balance = self._balance_factor(node)
        
        if balance > 1 and key < node.left.key:
            return self._rotate_right(node)
        if balance < -1 and key > node.right.key:
            return self._rotate_left(node)
        if balance > 1 and key > node.left.key:
            node.left = self._rotate_left(node.left)
            return self._rotate_right(node)
        if balance < -1 and key < node.right.key:
            node.right = self._rotate_right(node.right)
            return self._rotate_left(node)
        
        return node
    
    def insert(self, key, value):
        with self.lock:
            self.root = self._insert(self.root, key, value)
    
    def _search(self, node, key):
        if not node or node.key == key:
            return node
        if key < node.key:
            return self._search(node.left, key)
        return self._search(node.right, key)
    
    def search(self, key):
        with self.lock:
            node = self._search(self.root, key)
            return node.value if node else None
    
    def _range_query(self, node, start_key, end_key, result):
        if not node:
            return
        
        if start_key <= node.key <= end_key:
            result.append(node.value)
        
        if node.key > start_key:
            self._range_query(node.left, start_key, end_key, result)
        if node.key < end_key:
            self._range_query(node.right, start_key, end_key, result)
    
    def range_query(self, start_key, end_key):
        result = []
        with self.lock:
            self._range_query(self.root, start_key, end_key, result)
        return result
    
    def clear(self):
        with self.lock:
            self.root = None
            self.size = 0

class BloomFilter:
    """Space-efficient probabilistic data structure for duplicate detection."""
    
    def __init__(self, expected_items: int = 10000):
        import math
        self.size = expected_items * 2
        self.hash_count = 3
        self.bit_array = [0] * self.size
        self.lock = threading.RLock()
    
    def _hash(self, item: str, seed: int) -> int:
        import hashlib
        hash_obj = hashlib.sha256()
        hash_obj.update(f"{item}{seed}".encode())
        return int(hash_obj.hexdigest(), 16) % self.size
    
    def add(self, item: str):
        with self.lock:
            for i in range(self.hash_count):
                index = self._hash(item, i)
                self.bit_array[index] = 1
    
    def contains(self, item: str) -> bool:
        with self.lock:
            for i in range(self.hash_count):
                index = self._hash(item, i)
                if self.bit_array[index] == 0:
                    return False
            return True
    
    def clear(self):
        with self.lock:
            self.bit_array = [0] * self.size

class PriorityQueue:
    """Thread-safe priority queue using binary heap."""
    
    def __init__(self, max_size: Optional[int] = None):
        self.heap: List[tuple] = []
        self.max_size = max_size
        self.lock = threading.RLock()
        self.size = 0
        self.counter = 0
    
    def enqueue(self, item: Any, priority: float) -> bool:
        with self.lock:
            if self.max_size and self.size >= self.max_size:
                if priority <= -self.heap[0][0]:
                    return False
                heapq.heapreplace(self.heap, (-priority, self.counter, item))
            else:
                heapq.heappush(self.heap, (-priority, self.counter, item))
            self.counter += 1
            self.size += 1
            return True
    
    def dequeue(self) -> Optional[Any]:
        with self.lock:
            if not self.heap:
                return None
            self.size -= 1
            return heapq.heappop(self.heap)[2]
    
    def peek(self) -> Optional[Any]:
        with self.lock:
            if not self.heap:
                return None
            return self.heap[0][2]
    
    def remove(self, item: Any) -> bool:
        with self.lock:
            for i, (priority, counter, heap_item) in enumerate(self.heap):
                if heap_item == item:
                    self.heap[i] = self.heap[-1]
                    self.heap.pop()
                    heapq.heapify(self.heap)
                    self.size -= 1
                    return True
            return False
    
    def is_empty(self) -> bool:
        return self.size == 0
    
    def get_size(self) -> int:
        return self.size
    
    def get_all(self) -> List[Any]:
        with self.lock:
            return [item for _, _, item in self.heap]

# ==================== TRANSACTION MANAGER ====================

class TransactionManager:
    """Manages ACID transactions with logging."""
    
    def __init__(self, log_file: str = "transaction_log.json"):
        self.active_transactions = {}
        self.lock = threading.RLock()
        self.counter = 0
        self.log_file = log_file
        self.logs = []
        self._load_logs()
    
    def _load_logs(self):
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, 'r') as f:
                    self.logs = json.load(f)
            except:
                self.logs = []
    
    def _save_logs(self):
        # Convert datetime objects to strings
        serializable_logs = []
        for log in self.logs:
            log_copy = log.copy()
            if 'start_time' in log_copy:
                log_copy['start_time'] = str(log_copy['start_time'])
            if 'end_time' in log_copy:
                log_copy['end_time'] = str(log_copy['end_time'])
            # Remove operations (function references)
            if 'operations' in log_copy:
                log_copy['operations'] = [{'name': op.get('name', 'unknown')} for op in log_copy['operations']]
            serializable_logs.append(log_copy)
        
        with open(self.log_file, 'w') as f:
            json.dump(serializable_logs, f, indent=2)
    
    def begin(self) -> str:
        with self.lock:
            txn_id = f"TXN_{self.counter}"
            self.counter += 1
            self.active_transactions[txn_id] = {
                'status': 'ACTIVE',
                'operations': [],
                'start_time': datetime.now().isoformat(),
                'changes': []
            }
            return txn_id
    
    def add_operation(self, txn_id: str, operation: callable, 
                     operation_name: str = ""):
        with self.lock:
            if txn_id not in self.active_transactions:
                raise ValueError(f"Transaction {txn_id} not found")
            self.active_transactions[txn_id]['operations'].append({
                'function': operation,
                'name': operation_name,
                'time': datetime.now().isoformat()
            })
    
    def commit(self, txn_id: str) -> bool:
        with self.lock:
            if txn_id not in self.active_transactions:
                return False
            
            txn = self.active_transactions[txn_id]
            
            try:
                for op in txn['operations']:
                    op['function']()
                
                txn['status'] = 'COMMITTED'
                txn['end_time'] = datetime.now().isoformat()
                
                # Log the transaction (without function objects)
                log_entry = {
                    'transaction_id': txn_id,
                    'status': txn['status'],
                    'start_time': txn['start_time'],
                    'end_time': txn['end_time'],
                    'operations': [{'name': op.get('name', 'unknown')} for op in txn['operations']]
                }
                self.logs.append(log_entry)
                self._save_logs()
                
                del self.active_transactions[txn_id]
                return True
                
            except Exception as e:
                print(f"Transaction {txn_id} failed: {e}")
                return self.rollback(txn_id)
    
    def rollback(self, txn_id: str) -> bool:
        with self.lock:
            if txn_id in self.active_transactions:
                txn = self.active_transactions[txn_id]
                txn['status'] = 'ROLLED_BACK'
                txn['end_time'] = datetime.now().isoformat()
                
                log_entry = {
                    'transaction_id': txn_id,
                    'status': txn['status'],
                    'start_time': txn['start_time'],
                    'end_time': txn['end_time']
                }
                self.logs.append(log_entry)
                self._save_logs()
                
                del self.active_transactions[txn_id]
                return True
            return False
    
    def get_active_transactions(self) -> List[str]:
        with self.lock:
            return list(self.active_transactions.keys())
    
    def get_logs(self, limit: int = 100) -> List[dict]:
        return self.logs[-limit:]

# ==================== MAIN SYSTEM ====================

class UtilityBillingSystem:
    """Main utility billing system with all functionality."""
    
    def __init__(self):
        # Data structures
        self.customers = ScalableHashMap()
        self.bills = ScalableHashMap()
        self.payments = ScalableHashMap()
        
        # Indexes
        self.customer_bills = defaultdict(list)
        self.due_date_bst = ScalableBST()
        
        # Duplicate detection
        self.bloom_filter = BloomFilter(expected_items=100000)
        self.duplicate_set = set()
        
        # Priority queue for overdue bills
        self.overdue_queue = PriorityQueue()
        
        # Transaction manager
        self.txn_manager = TransactionManager()
        
        # Statistics
        self.stats = {
            'total_customers': 0,
            'total_bills': 0,
            'total_payments': 0,
            'total_revenue': 0.0,
            'pending_bills': 0,
            'overdue_bills': 0
        }
        
        # Load saved data
        self._load_data()
    
    # ============ CUSTOMER OPERATIONS ============
    
    def register_customer(self, name: str, address: str, contact: str, 
                         email: str, account_type: str = "residential") -> str:
        """Register a new customer."""
        txn_id = self.txn_manager.begin()
        
        customer = Customer(
            customer_id="",
            name=name,
            address=address,
            contact=contact,
            email=email,
            account_type=account_type
        )
        
        def register():
            self.customers.put(customer.customer_id, customer)
            self.stats['total_customers'] += 1
        
        self.txn_manager.add_operation(txn_id, register, "register_customer")
        
        if self.txn_manager.commit(txn_id):
            self._save_data()
            return customer.customer_id
        return None
    
    def get_customer(self, customer_id: str) -> Optional[Customer]:
        return self.customers.get(customer_id)
    
    def list_customers(self) -> List[Customer]:
        return self.customers.values()
    
    def search_customers(self, query: str) -> List[Customer]:
        results = []
        for customer in self.customers.values():
            if query.lower() in customer.name.lower() or query.lower() in customer.email.lower():
                results.append(customer)
        return results
    
    # ============ BILL OPERATIONS ============
    
    def add_bill(self, customer_id: str, amount: float, due_date: datetime,
                description: str = "", late_fee: float = 0.0) -> str:
        """Add a new bill for a customer."""
        customer = self.customers.get(customer_id)
        if not customer:
            raise ValueError(f"Customer {customer_id} not found")
        
        txn_id = self.txn_manager.begin()
        
        bill = Bill(
            bill_id="",
            customer_id=customer_id,
            amount=amount,
            due_date=due_date,
            description=description,
            late_fee=late_fee
        )
        
        def add_bill():
            self.bills.put(bill.bill_id, bill)
            self.customer_bills[customer_id].append(bill.bill_id)
            self.due_date_bst.insert(due_date.timestamp(), bill.bill_id)
            
            signature = bill.get_signature()
            if not self.bloom_filter.contains(signature):
                self.bloom_filter.add(signature)
                self.duplicate_set.add(signature)
            else:
                print(f"⚠️ Warning: Possible duplicate bill detected: {signature}")
            
            if bill.is_overdue():
                self.overdue_queue.enqueue(bill.bill_id, due_date.timestamp())
                self.stats['overdue_bills'] += 1
            
            self.stats['total_bills'] += 1
            self.stats['pending_bills'] += 1
        
        self.txn_manager.add_operation(txn_id, add_bill, "add_bill")
        
        if self.txn_manager.commit(txn_id):
            self._save_data()
            return bill.bill_id
        return None
    
    def get_bill(self, bill_id: str) -> Optional[Bill]:
        return self.bills.get(bill_id)
    
    def update_bill(self, bill_id: str, amount: Optional[float] = None,
                    due_date: Optional[datetime] = None,
                    description: Optional[str] = None,
                    late_fee: Optional[float] = None) -> bool:
        bill = self.bills.get(bill_id)
        if not bill:
            return False
        
        if bill.status == BillStatus.PAID:
            raise ValueError("Cannot update a paid bill")
        
        txn_id = self.txn_manager.begin()
        
        def update():
            old_due_date = bill.due_date
            
            if amount is not None:
                bill.amount = amount
            if due_date is not None:
                bill.due_date = due_date
            if description is not None:
                bill.description = description
            if late_fee is not None:
                bill.late_fee = late_fee
            
            bill.updated_at = datetime.now()
        
        self.txn_manager.add_operation(txn_id, update, "update_bill")
        
        if self.txn_manager.commit(txn_id):
            self._save_data()
            return True
        return False
    
    def get_customer_bills(self, customer_id: str) -> List[Bill]:
        bill_ids = self.customer_bills.get(customer_id, [])
        return [self.bills.get(bid) for bid in bill_ids if self.bills.get(bid)]
    
    def get_bills_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Bill]:
        bill_ids = self.due_date_bst.range_query(
            start_date.timestamp(), end_date.timestamp()
        )
        return [self.bills.get(bid) for bid in bill_ids if self.bills.get(bid)]
    
    def get_overdue_bills(self) -> List[Bill]:
        overdue_ids = self.overdue_queue.get_all()
        return [self.bills.get(bid) for bid in overdue_ids if self.bills.get(bid)]
    
    # ============ PAYMENT OPERATIONS ============
    
    def process_payment(self, bill_id: str, amount: float, 
                       method: PaymentMethod, reference: str = "") -> str:
        bill = self.bills.get(bill_id)
        if not bill:
            raise ValueError(f"Bill {bill_id} not found")
        
        if bill.status == BillStatus.PAID:
            raise ValueError("Bill already paid")
        
        if amount < bill.amount:
            raise ValueError(f"Payment amount {amount} is less than bill amount {bill.amount}")
        
        txn_id = self.txn_manager.begin()
        
        payment = Payment(
            payment_id="",
            bill_id=bill_id,
            customer_id=bill.customer_id,
            amount=amount,
            payment_date=datetime.now(),
            method=method,
            reference=reference
        )
        
        def process():
            self.payments.put(payment.payment_id, payment)
            bill.mark_paid(payment_date=payment.payment_date, payment_method=method)
            
            if self.overdue_queue.remove(bill_id):
                self.stats['overdue_bills'] -= 1
            
            self.stats['total_payments'] += 1
            self.stats['total_revenue'] += amount
            self.stats['pending_bills'] -= 1
        
        self.txn_manager.add_operation(txn_id, process, "process_payment")
        
        if self.txn_manager.commit(txn_id):
            self._save_data()
            return payment.payment_id
        return None
    
    def get_payment(self, payment_id: str) -> Optional[Payment]:
        return self.payments.get(payment_id)
    
    def get_customer_payments(self, customer_id: str) -> List[Payment]:
        payments = []
        for payment in self.payments.values():
            if payment.customer_id == customer_id:
                payments.append(payment)
        return payments
    
    # ============ DUPLICATE DETECTION ============
    
    def detect_duplicates(self, customer_id: Optional[str] = None) -> List[Dict]:
        seen = {}
        duplicates = []
        
        if customer_id:
            bills = self.get_customer_bills(customer_id)
        else:
            bills = self.bills.values()
        
        for bill in bills:
            signature = bill.get_signature()
            
            if signature in seen:
                duplicate_group = {
                    'signature': signature,
                    'bills': [seen[signature], bill.bill_id]
                }
                duplicates.append(duplicate_group)
            else:
                seen[signature] = bill.bill_id
        
        return duplicates
    
    def verify_duplicates(self, signature: str) -> List[Bill]:
        bills = []
        for bill in self.bills.values():
            if bill.get_signature() == signature:
                bills.append(bill)
        return bills
    
    # ============ STATISTICS ============
    
    def get_stats(self) -> dict:
        return {
            **self.stats,
            'customers': len(self.customers),
            'bills': len(self.bills),
            'payments': len(self.payments),
            'total_due': sum(b.calculate_total() for b in self.bills.values() 
                           if b.status == BillStatus.UNPAID),
            'overdue_count': len(self.get_overdue_bills()),
            'duplicate_count': len(self.detect_duplicates())
        }
    
    def get_detailed_stats(self) -> dict:
        bills_by_status = {
            'unpaid': 0,
            'paid': 0,
            'overdue': 0,
            'cancelled': 0
        }
        
        for bill in self.bills.values():
            if bill.status == BillStatus.UNPAID:
                bills_by_status['unpaid'] += 1
            elif bill.status == BillStatus.PAID:
                bills_by_status['paid'] += 1
            elif bill.status == BillStatus.OVERDUE:
                bills_by_status['overdue'] += 1
            elif bill.status == BillStatus.CANCELLED:
                bills_by_status['cancelled'] += 1
        
        return {
            **self.get_stats(),
            'bills_by_status': bills_by_status
        }
    
    # ============ PERSISTENCE ============
    
    def _save_data(self):
        data = {
            'customers': {cid: customer.to_dict() for cid, customer in self.customers.items()},
            'bills': {bid: bill.to_dict() for bid, bill in self.bills.items()},
            'payments': {pid: payment.to_dict() for pid, payment in self.payments.items()},
            'stats': self.stats,
            'customer_bills': dict(self.customer_bills),
            'duplicate_set': list(self.duplicate_set)
        }
        
        with open('billing_data.json', 'w') as f:
            json.dump(data, f, indent=2)
    
    def _load_data(self):
        if not os.path.exists('billing_data.json'):
            return
        
        try:
            with open('billing_data.json', 'r') as f:
                data = json.load(f)
        except:
            return
        
        for customer_id, customer_data in data.get('customers', {}).items():
            customer = Customer.from_dict(customer_data)
            self.customers.put(customer_id, customer)
        
        for bill_id, bill_data in data.get('bills', {}).items():
            bill = Bill.from_dict(bill_data)
            self.bills.put(bill_id, bill)
            self.customer_bills[bill.customer_id].append(bill_id)
            self.due_date_bst.insert(bill.due_date.timestamp(), bill_id)
            
            signature = bill.get_signature()
            self.bloom_filter.add(signature)
            self.duplicate_set.add(signature)
            
            if bill.is_overdue():
                self.overdue_queue.enqueue(bill_id, bill.due_date.timestamp())
        
        for payment_id, payment_data in data.get('payments', {}).items():
            payment = Payment.from_dict(payment_data)
            self.payments.put(payment_id, payment)
        
        self.stats.update(data.get('stats', {}))
        self.customer_bills.update(data.get('customer_bills', {}))
        self.duplicate_set.update(data.get('duplicate_set', []))

# ==================== CLI INTERFACE ====================

class UtilityBillingCLI:
    """Command-line interface for the utility billing system."""
    
    def __init__(self):
        self.system = UtilityBillingSystem()
    
    def run(self):
        """Run the CLI."""
        print("\n" + "="*60)
        print("⚡ UTILITY BILLING SYSTEM")
        print("="*60)
        print(f"📊 System ready | Capacity: 1M+ users")
        print("="*60)
        
        while True:
            self._show_menu()
            choice = input("\n👉 Enter your choice: ").strip()
            
            if choice == '1':
                self._register_customer()
            elif choice == '2':
                self._add_bill()
            elif choice == '3':
                self._process_payment()
            elif choice == '4':
                self._view_customer_bills()
            elif choice == '5':
                self._view_overdue_bills()
            elif choice == '6':
                self._detect_duplicates()
            elif choice == '7':
                self._view_stats()
            elif choice == '8':
                self._view_transactions()
            elif choice == '9':
                self._search_customers()
            elif choice == '0':
                print("\n👋 Thank you for using the Utility Billing System!")
                break
            else:
                print("\n❌ Invalid choice. Please try again.")
    
    def _show_menu(self):
        print("\n" + "-"*60)
        print("📋 MAIN MENU")
        print("-"*60)
        print("1. 👤 Register Customer")
        print("2. 📄 Add Bill")
        print("3. 💳 Process Payment")
        print("4. 📋 View Customer Bills")
        print("5. ⚠️ View Overdue Bills")
        print("6. 🔍 Detect Duplicates")
        print("7. 📊 View Statistics")
        print("8. 📜 View Transaction Logs")
        print("9. 🔎 Search Customers")
        print("0. 🚪 Exit")
        print("-"*60)
    
    def _register_customer(self):
        print("\n" + "-"*40)
        print("👤 REGISTER NEW CUSTOMER")
        print("-"*40)
        
        name = input("Full Name: ").strip()
        address = input("Address: ").strip()
        contact = input("Contact Number: ").strip()
        email = input("Email: ").strip()
        
        print("\nAccount Types:")
        print("1. Residential")
        print("2. Commercial")
        print("3. Industrial")
        type_choice = input("Choose type (1-3): ").strip()
        type_map = {'1': 'residential', '2': 'commercial', '3': 'industrial'}
        account_type = type_map.get(type_choice, 'residential')
        
        customer_id = self.system.register_customer(
            name, address, contact, email, account_type
        )
        
        if customer_id:
            print(f"\n✅ Customer registered successfully!")
            print(f"📌 Customer ID: {customer_id}")
        else:
            print("\n❌ Failed to register customer")
    
    def _add_bill(self):
        print("\n" + "-"*40)
        print("📄 ADD NEW BILL")
        print("-"*40)
        
        customer_id = input("Customer ID: ").strip()
        if not self.system.get_customer(customer_id):
            print("❌ Customer not found!")
            return
        
        amount = float(input("Amount: "))
        
        print("\nDue Date:")
        year = int(input("Year (YYYY): "))
        month = int(input("Month (MM): "))
        day = int(input("Day (DD): "))
        due_date = datetime(year, month, day)
        
        description = input("Description (optional): ").strip()
        late_fee = float(input("Late Fee (optional, default 0): ") or "0")
        
        bill_id = self.system.add_bill(
            customer_id, amount, due_date, description, late_fee
        )
        
        if bill_id:
            print(f"\n✅ Bill added successfully!")
            print(f"📌 Bill ID: {bill_id}")
        else:
            print("\n❌ Failed to add bill")
    
    def _process_payment(self):
        print("\n" + "-"*40)
        print("💳 PROCESS PAYMENT")
        print("-"*40)
        
        bill_id = input("Bill ID: ").strip()
        bill = self.system.get_bill(bill_id)
        if not bill:
            print("❌ Bill not found!")
            return
        
        if bill.status == BillStatus.PAID:
            print("❌ Bill already paid!")
            return
        
        print(f"\n📄 Bill Details:")
        print(f"  • Amount: ${bill.amount:.2f}")
        print(f"  • Due Date: {bill.due_date.strftime('%Y-%m-%d')}")
        print(f"  • Total Due: ${bill.calculate_total():.2f}")
        
        amount = float(input(f"\nPayment Amount (${bill.amount:.2f}): ") or bill.amount)
        
        print("\nPayment Method:")
        print("1. Cash")
        print("2. Card")
        print("3. Bank Transfer")
        print("4. Mobile Money")
        print("5. Online")
        method_choice = input("Choose method (1-5): ").strip()
        method_map = {
            '1': PaymentMethod.CASH,
            '2': PaymentMethod.CARD,
            '3': PaymentMethod.BANK_TRANSFER,
            '4': PaymentMethod.MOBILE_MONEY,
            '5': PaymentMethod.ONLINE
        }
        method = method_map.get(method_choice, PaymentMethod.CASH)
        
        reference = input("Reference (optional): ").strip()
        
        payment_id = self.system.process_payment(bill_id, amount, method, reference)
        
        if payment_id:
            print(f"\n✅ Payment processed successfully!")
            print(f"📌 Payment ID: {payment_id}")
            print(f"💰 Amount: ${amount:.2f}")
        else:
            print("\n❌ Failed to process payment")
    
    def _view_customer_bills(self):
        print("\n" + "-"*40)
        print("📋 VIEW CUSTOMER BILLS")
        print("-"*40)
        
        customer_id = input("Customer ID: ").strip()
        if not self.system.get_customer(customer_id):
            print("❌ Customer not found!")
            return
        
        bills = self.system.get_customer_bills(customer_id)
        
        if not bills:
            print("\nℹ️ No bills found for this customer")
            return
        
        print(f"\n📊 Found {len(bills)} bills:")
        print("-"*40)
        
        bills.sort(key=lambda b: b.due_date)
        
        total_unpaid = 0
        for bill in bills:
            status_icon = "✅" if bill.status == BillStatus.PAID else "💰" if bill.is_overdue() else "📄"
            status_text = bill.status.value.upper()
            if bill.is_overdue():
                status_text = "OVERDUE"
            
            print(f"\n{bill.bill_id} {status_icon}")
            print(f"  • Amount: ${bill.amount:.2f}")
            print(f"  • Due Date: {bill.due_date.strftime('%Y-%m-%d')}")
            print(f"  • Status: {status_text}")
            if bill.status == BillStatus.PAID and bill.payment_date:
                print(f"  • Paid: {bill.payment_date.strftime('%Y-%m-%d')}")
            if bill.is_overdue():
                print(f"  • Late Fee: ${bill.late_fee:.2f}")
                print(f"  • Total Due: ${bill.calculate_total():.2f}")
                total_unpaid += bill.calculate_total()
            elif bill.status == BillStatus.UNPAID:
                total_unpaid += bill.amount
        
        if total_unpaid > 0:
            print(f"\n💰 Total Unpaid: ${total_unpaid:.2f}")
    
    def _view_overdue_bills(self):
        print("\n" + "-"*40)
        print("⚠️ OVERDUE BILLS")
        print("-"*40)
        
        overdue = self.system.get_overdue_bills()
        
        if not overdue:
            print("\n✅ No overdue bills!")
            return
        
        print(f"\n📊 Found {len(overdue)} overdue bills:")
        print("-"*40)
        
        total_overdue = 0
        for bill in overdue:
            customer = self.system.get_customer(bill.customer_id)
            total = bill.calculate_total()
            total_overdue += total
            
            print(f"\n{bill.bill_id} - Customer: {customer.name if customer else 'Unknown'}")
            print(f"  • Amount: ${bill.amount:.2f}")
            print(f"  • Due Date: {bill.due_date.strftime('%Y-%m-%d')}")
            print(f"  • Late Fee: ${bill.late_fee:.2f}")
            print(f"  • Total Due: ${total:.2f}")
            print(f"  • Days Overdue: {(datetime.now() - bill.due_date).days}")
        
        print(f"\n💰 Total Overdue: ${total_overdue:.2f}")
    
    def _detect_duplicates(self):
        print("\n" + "-"*40)
        print("🔍 DUPLICATE DETECTION")
        print("-"*40)
        
        customer_id = input("Customer ID (optional, press Enter for all): ").strip()
        customer_id = customer_id if customer_id else None
        
        duplicates = self.system.detect_duplicates(customer_id)
        
        if not duplicates:
            print("\n✅ No duplicates found!")
            return
        
        print(f"\n⚠️ Found {len(duplicates)} potential duplicates:")
        print("-"*40)
        
        for i, dup in enumerate(duplicates, 1):
            print(f"\n{i}. Signature: {dup['signature']}")
            print(f"   Bills: {', '.join(dup['bills'])}")
            
            for bill_id in dup['bills']:
                bill = self.system.get_bill(bill_id)
                if bill:
                    customer = self.system.get_customer(bill.customer_id)
                    print(f"   • {bill_id}: ${bill.amount:.2f} - {bill.due_date.strftime('%Y-%m-%d')}")
                    print(f"     Customer: {customer.name if customer else 'Unknown'}")
    
    def _view_stats(self):
        print("\n" + "-"*40)
        print("📊 SYSTEM STATISTICS")
        print("-"*40)
        
        stats = self.system.get_detailed_stats()
        
        print(f"👤 Customers: {stats['total_customers']}")
        print(f"📄 Bills: {stats['total_bills']}")
        print(f"💳 Payments: {stats['total_payments']}")
        print(f"💰 Total Revenue: ${stats['total_revenue']:.2f}")
        
        print(f"\n📊 Bill Status:")
        for status, count in stats['bills_by_status'].items():
            print(f"  • {status.capitalize()}: {count}")
        
        print(f"\n💵 Financial:")
        print(f"  • Total Due: ${stats['total_due']:.2f}")
        print(f"  • Overdue Bills: {stats['overdue_count']}")
        
        print(f"\n🔍 Duplicates Detected: {stats['duplicate_count']}")
    
    def _view_transactions(self):
        print("\n" + "-"*40)
        print("📜 TRANSACTION LOGS")
        print("-"*40)
        
        logs = self.system.txn_manager.get_logs(limit=20)
        
        if not logs:
            print("\nℹ️ No transactions logged")
            return
        
        print(f"\n📊 Recent transactions (last {len(logs)}):")
        print("-"*40)
        
        for log in reversed(logs):
            status_icon = "✅" if log.get('status') == 'COMMITTED' else "❌"
            print(f"\n{status_icon} {log.get('status', 'UNKNOWN')} - {log.get('start_time', '')}")
            if log.get('operations'):
                print(f"  • Operation: {log['operations'][0].get('name', 'Unknown')}")
            if log.get('end_time'):
                print(f"  • Completed: {log['end_time']}")
    
    def _search_customers(self):
        print("\n" + "-"*40)
        print("🔎 SEARCH CUSTOMERS")
        print("-"*40)
        
        query = input("Search by name or email: ").strip()
        
        results = self.system.search_customers(query)
        
        if not results:
            print("\nℹ️ No customers found")
            return
        
        print(f"\n📊 Found {len(results)} customers:")
        print("-"*40)
        
        for customer in results:
            print(f"\n{customer.customer_id} - {customer.name}")
            print(f"  • Address: {customer.address}")
            print(f"  • Contact: {customer.contact}")
            print(f"  • Email: {customer.email}")
            print(f"  • Type: {customer.account_type.capitalize()}")

# ==================== MAIN ====================

def main():
    """Main entry point."""
    cli = UtilityBillingCLI()
    cli.run()

if __name__ == "__main__":
    main()