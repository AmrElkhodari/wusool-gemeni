balance = 0.0

def deposit(amount):
    global balance
    if amount <= 0:
        print("Enter a positive amount.")
    else:
        balance = balance + amount
        print("Deposited:", amount)
        print("Current balance:", balance)

def withdraw(amount):
    global balance
    if amount <= 0:
        print("Enter a positive amount.")
    elif amount > balance:
        print("Error: Not enough balance.")
    else:
        balance = balance - amount
        print("Withdrawn:", amount)
        print("Current balance:", balance)

def check_balance():
    print("Current balance:", balance)

while True:
    print("\n1. Deposit")
    print("2. Withdraw")
    print("3. Check Balance")
    print("4. Exit")
    choice = input("Choose an option (1-4): ")

    if choice == "1":
        amt = float(input("Enter deposit amount: "))
        deposit(amt)
    elif choice == "2":
        amt = float(input("Enter withdraw amount: "))
        withdraw(amt)
    elif choice == "3":
        check_balance()
    elif choice == "4":
        print("Goodbye.")
        break
    else:
        print("Invalid choice.")