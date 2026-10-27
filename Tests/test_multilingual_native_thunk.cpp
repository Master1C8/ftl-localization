#include <cassert>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <sys/mman.h>
#include <vector>

// Standalone ABI proof, not a game copy or game-runtime acceptance.
int main(int argc, char **argv) {
    assert(argc >= 3 && sizeof(std::string) == 24);
    const int added = argc - 2;
    std::ifstream stream(argv[1], std::ios::binary);
    std::vector<char> code((std::istreambuf_iterator<char>(stream)), {});
    assert(!code.empty() && code.size() < 4096);
    void *memory = mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
    assert(memory != MAP_FAILED);
    memcpy(memory, code.data(), code.size());
    std::vector<std::string> values;
    values.reserve(10 + added);
    for (int i = 0; i < 10; ++i) values.emplace_back("built-in-" + std::to_string(i));
    struct Layout { std::string *begin, *end, *capacity; };
    static_assert(sizeof(values) == sizeof(Layout));
    auto *layout = reinterpret_cast<Layout *>(&values);
    auto **end = reinterpret_cast<std::string **>(static_cast<char *>(memory) + 4096);
    *end = layout->end - 1; // The displaced original increment follows #10 construction.
    assert(mprotect(memory, 4096, PROT_READ | PROT_EXEC) == 0);
    reinterpret_cast<void (*)()>(memory)();
    layout->end = *end;
    assert(values.size() == 10 + added && values.capacity() == 10 + added);
    for (int i = 0; i < 10; ++i) assert(values[i] == "built-in-" + std::to_string(i));
    for (int i = 0; i < added; ++i) assert(values[10 + i] == argv[2 + i]);
    munmap(memory, 8192);
    std::cout << "PASS: macOS x86_64 libc++ vector retains all ten entries and appends every explicit code in order; destructors complete.\n";
}
