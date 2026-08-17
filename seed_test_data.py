# seed_test_data.py
# Test uchun 2-3 ta "mas'ul inspektor" yozuvini bazaga qo'shadi.
# Faqat bir marta ishga tushiring: python seed_test_data.py

import database

database.init_db()

test_inspectors = [
    ("Surxondaryo", "Termiz tumani", "Aziz Karimov", "+998901112233"),
    ("Surxondaryo", "Sherobod tumani", "Bekzod Yusupov", "+998907778899"),
    ("Surxondaryo", "Denov tumani", "Davron Nazarov", "+998905556677"),
]

for viloyat, tuman, fio, phone in test_inspectors:
    new_id = database.add_responsible_inspector(viloyat, tuman, fio, phone)
    print(f"Qo'shildi: #{new_id} — {fio} ({tuman})")

# Test mashinalar/haydovchilar (4-BOSQICH) — bularni haqiqiy ma'lumotlar bilan
# almashtiring. Haydovchi keyin botda /haydovchi orqali shu telefon raqami
# bilan bog'lanadi.
test_drivers = [
    ("01 A 123 BB", "Bekzod Rahimov", "+998901112233", "Termiz shahri"),
    ("01 A 456 CC", "Sardor Yoqubov", "+998907778899", "Denov tumani"),
]
for mashina_raqami, fio, phone, tuman in test_drivers:
    database.add_driver(mashina_raqami, fio, phone, tuman)
    print(f"Mashina qo'shildi: {fio} — {mashina_raqami} ({tuman})")

print("\nTayyor! Bularni haqiqiy ma'lumotlar bilan almashtirish uchun "
      "dispetcher panelidagi \"🚒 Mashinalar\" oynasi yoki to'g'ridan-to'g'ri "
      "shu skriptni tahrirlang.")
