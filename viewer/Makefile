miolab: main.cpp Makefile
	$(CXX) $(CXXFLAGS) -std=c++17 -O2 -Wall -Wextra -fPIC main.cpp -o $@ $(shell pkg-config --cflags --libs Qt6Widgets)

.PHONY: clean
clean:
	rm -f miolab
