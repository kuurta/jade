from memory import setup_database, save_memory, search_memory


setup_database()

save_memory("I really like aviation.")
save_memory("My favorite programming language is Python.")
save_memory("I enjoy basketball.")


results = search_memory("aviation")


print("Search results:")

for memory in results:
    print("-", memory)